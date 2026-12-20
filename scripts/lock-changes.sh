#!/usr/bin/env bash
# lock-changes.sh - lists the packages that changed between two versions of uv.lock.
#
#   bash scripts/lock-changes.sh <base uv.lock> <head uv.lock>
#
# The AI review (.github/workflows/ai-review.yml) gives the reviewer this list instead of the diff of
# uv.lock, which is long and generated: the list is enough to spot an unexpected package, version or
# source (e.g. a package that moves from PyPI to a git URL), and it leaves the reviewer's turns for
# the code. Pass an empty file as the base when the base has no uv.lock.
#
# Reads only the name, version and source of each [[package]] table, as uv writes them: one key per
# line at the start of the line. The lock is part of the pull request, so its text is data: it only
# goes into the output, never into shell code.
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: bash scripts/lock-changes.sh <base uv.lock> <head uv.lock>" >&2
  exit 2
fi
for file in "$1" "$2"; do
  if [[ ! -f "$file" || ! -r "$file" ]]; then
    echo "lock-changes: cannot read $file" >&2
    exit 1
  fi
done

# Prints "name<TAB>version<TAB>source" for every package, sorted. A package without a version (the
# workspace root) gets "-"; one that uv locks in two versions gives two lines.
packages() {
  awk '
    function flush() {
      if (in_package && name != "") printf "%s\t%s\t%s\n", name, version, source
      in_package = 0; name = ""; version = "-"; source = "-"
    }
    # Unquotes a TOML string, or turns an inline table into "key=value, ...".
    function value(text) {
      sub(/^[^=]*=[ \t]*/, "", text)
      gsub(/^\{[ \t]*|[ \t]*\}$/, "", text)
      gsub(/[ \t]*=[ \t]*/, "=", text)
      gsub(/"/, "", text)
      gsub(/[[:cntrl:]]/, "?", text)
      return text
    }
    /^\[\[package\]\][ \t]*$/ { flush(); in_package = 1; next }
    /^\[/ { flush(); next }
    in_package && /^name[ \t]*=/ { name = value($0) }
    in_package && /^version[ \t]*=/ { version = value($0) }
    in_package && /^source[ \t]*=/ { source = value($0) }
    END { flush() }
  ' "$1" | LC_ALL=C sort
}

base=$(packages "$1")
head=$(packages "$2")

# Groups the lines by name: "name<TAB>version (source)[, version (source)]".
by_name() {
  awk -F '\t' '
    { entry = $2 " (" $3 ")"; seen[$1] = ($1 in seen) ? seen[$1] ", " entry : entry }
    END { for (name in seen) printf "%s\t%s\n", name, seen[name] }
  ' | LC_ALL=C sort
}

LC_ALL=C join -t $'\t' -a 1 -a 2 -e '' -o 0,1.2,2.2 \
  <(printf '%s\n' "$base" | sed '/^$/d' | by_name) \
  <(printf '%s\n' "$head" | sed '/^$/d' | by_name) |
  awk -F '\t' '
    $2 == "" { added++;   lines[++n] = "added    " $1 " " $3; next }
    $3 == "" { removed++; lines[++n] = "removed  " $1 " " $2; next }
    $2 != $3 { changed++; lines[++n] = "changed  " $1 " " $2 " -> " $3 }
    END {
      printf "uv.lock: %d added, %d removed, %d changed\n", added, removed, changed
      for (i = 1; i <= n; i++) print lines[i]
    }
  '
