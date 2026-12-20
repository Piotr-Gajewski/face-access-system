#!/usr/bin/env bash
# Tests for scripts/lock-changes.sh. Run from the repository root:
#
#   bash scripts/tests/lock-changes.test.sh
#
# Needs only bash and the usual text tools. Exits with 1 if any test fails.
set -uo pipefail

SCRIPT="scripts/lock-changes.sh"
FAILED=0
PASSED=0
TMP=$(mktemp -d)
trap 'rm -r "$TMP"' EXIT

pass() { PASSED=$((PASSED+1)); }
fail() { printf 'FAIL: %s\n' "$1"; FAILED=$((FAILED+1)); }

# lock <file> <name version source>...: writes a small uv.lock with these packages. A version or
# source of "-" leaves that key out; each package also gets the sub-tables and inline arrays that
# uv writes, so the script must ignore their "name =" keys.
lock() {
  local file="$TMP/$1" name version source
  shift
  printf 'version = 1\nrevision = 5\nrequires-python = "==3.12.*"\n\n[manifest]\nmembers = [\n    "member",\n]\n' > "$file"
  while [[ $# -gt 0 ]]; do
    name="$1" version="$2" source="$3"
    shift 3
    {
      printf '\n[[package]]\nname = "%s"\n' "$name"
      if [[ "$version" != "-" ]]; then printf 'version = "%s"\n' "$version"; fi
      if [[ "$source" != "-" ]]; then printf 'source = %s\n' "$source"; fi
      printf 'dependencies = [\n    { name = "other" },\n]\n'
      printf 'wheels = [\n    { url = "https://example.invalid/%s.whl", hash = "sha256:00" },\n]\n' "$name"
      printf '\n[package.metadata]\nrequires-dist = [{ name = "other", specifier = ">=1" }]\n'
      printf '\n[package.optional-dependencies]\nname = [\n    { name = "fake" },\n]\n'
    } >> "$file"
  done
  printf '%s' "$file"
}

PYPI='{ registry = "https://pypi.org/simple" }'

# expect <description> <expected output> <base file> <head file>
expect() {
  local description="$1" want="$2" got
  got=$(bash "$SCRIPT" "$3" "$4" 2>&1)
  if [[ "$got" == "$want" ]]; then pass; else fail "$description"$'\n'"--- got:"$'\n'"$got"$'\n'"--- expected:"$'\n'"$want"; fi
}

# expect_exit <description> <exit code> <arguments>...
expect_exit() {
  local description="$1" want="$2" got
  shift 2
  bash "$SCRIPT" "$@" >/dev/null 2>&1
  got=$?
  if [[ "$got" -eq "$want" ]]; then pass; else fail "$description: exit $got, expected $want"; fi
}

# --- changes ---
base=$(lock base.lock numpy 2.5.5 "$PYPI" protobuf 7.36.2 "$PYPI" sortedcontainers 2.4.0 "$PYPI")
head=$(lock head.lock numpy 2.6.0 "$PYPI" onnxruntime 1.32.0 "$PYPI" sortedcontainers 2.4.0 "$PYPI")
expect "added, removed and changed packages; an unchanged one is not listed" \
"uv.lock: 1 added, 1 removed, 1 changed
changed  numpy 2.5.5 (registry=https://pypi.org/simple) -> 2.6.0 (registry=https://pypi.org/simple)
added    onnxruntime 1.32.0 (registry=https://pypi.org/simple)
removed  protobuf 7.36.2 (registry=https://pypi.org/simple)" "$base" "$head"

expect "the same lock has no changes" "uv.lock: 0 added, 0 removed, 0 changed" "$base" "$base"

head=$(lock git.lock numpy 2.5.5 '{ git = "https://example.invalid/numpy.git?rev=abc#abc" }' protobuf 7.36.2 "$PYPI" sortedcontainers 2.4.0 "$PYPI")
expect "a package that moves from PyPI to a git URL is changed, with both sources" \
"uv.lock: 0 added, 0 removed, 1 changed
changed  numpy 2.5.5 (registry=https://pypi.org/simple) -> 2.5.5 (git=https://example.invalid/numpy.git?rev=abc#abc)" "$base" "$head"

: > "$TMP/empty.lock"
head=$(lock members.lock root - '{ virtual = "." }' face-analysis 0.1.0 '{ editable = "libs/face-analysis" }')
expect "an empty base: every package is added; a package without a version gets -" \
"uv.lock: 2 added, 0 removed, 0 changed
added    face-analysis 0.1.0 (editable=libs/face-analysis)
added    root - (virtual=.)" "$TMP/empty.lock" "$head"

expect "an empty head: every package is removed" \
"uv.lock: 0 added, 2 removed, 0 changed
removed  face-analysis 0.1.0 (editable=libs/face-analysis)
removed  root - (virtual=.)" "$head" "$TMP/empty.lock"

base=$(lock two-base.lock numpy 2.5.5 "$PYPI")
head=$(lock two-head.lock numpy 2.5.5 "$PYPI" numpy 1.26.4 "$PYPI")
expect "a package locked in two versions shows both" \
"uv.lock: 0 added, 0 removed, 1 changed
changed  numpy 2.5.5 (registry=https://pypi.org/simple) -> 1.26.4 (registry=https://pypi.org/simple), 2.5.5 (registry=https://pypi.org/simple)" "$base" "$head"

# --- untrusted text is data, not code ---
marker="$TMP/marker"
head=$(lock evil.lock "\$(touch $marker)" '1.0`touch '"$marker"'`' "$PYPI")
bash "$SCRIPT" "$TMP/empty.lock" "$head" >/dev/null 2>&1
if [[ -e "$marker" ]]; then fail "text from the lock file was run as code"; else pass; fi

printf '[[package]]\nname = "a\033]0;x\007b"\nversion = "1.0"\n' > "$TMP/control.lock"
got=$(bash "$SCRIPT" "$TMP/empty.lock" "$TMP/control.lock")
if [[ "$got" == *$'\033'* || "$got" == *$'\007'* ]]; then fail "control characters reach the output"; else pass; fi

# --- invalid use ---
expect_exit "no arguments" 2
expect_exit "one argument" 2 "$TMP/empty.lock"
expect_exit "three arguments" 2 "$TMP/empty.lock" "$TMP/empty.lock" "$TMP/empty.lock"
expect_exit "a missing base" 1 "$TMP/missing.lock" "$TMP/empty.lock"
expect_exit "a missing head" 1 "$TMP/empty.lock" "$TMP/missing.lock"
expect_exit "a directory" 1 "$TMP" "$TMP/empty.lock"

# --- the real lock file parses ---
got=$(bash "$SCRIPT" "$TMP/empty.lock" uv.lock | head -n 1)
# One line per name: a package locked in two versions counts once.
count=$(grep -A 1 '^\[\[package\]\]' uv.lock | grep '^name = ' | sort -u | wc -l)
if [[ "$got" == "uv.lock: $count added, 0 removed, 0 changed" ]]; then pass; else fail "uv.lock: '$got', expected $count names"; fi

echo "lock-changes: $PASSED passed, $FAILED failed"
[[ $FAILED -eq 0 ]]
