#!/usr/bin/env bash
# Upstream bug candidate: whitelist.prefix uses strings.HasPrefix without a
# directory boundary, so a prefix authorizes Configuration files in sibling
# directories that merely share the prefix. Verified against v2.38.2.
#
# Usage:
#   tools/upstream-whitelist-prefix-check.sh [PATH_TO_UPSTREAM_DIRENV]
#   DIRENV_UPSTREAM_BIN=/path/to/direnv tools/upstream-whitelist-prefix-check.sh
#
# Build the reference with:
#   (cd upstream && CGO_ENABLED=0 go build -o /tmp/opencode/direnv-upstream .)
#
# PART A inspects the upstream sources; PART B asks `direnv status --json`
# about an .envrc in a sibling directory, without ever running `direnv allow`.
#
# Exit 0: the weakness was reproduced for the tested binary.
# Exit 1: one or more checks failed (for example, upstream added a boundary).
# Exit 2: missing binary, sources or dependency.
set -u

DIRENV_BIN="${1:-${DIRENV_UPSTREAM_BIN:-}}"
if [ -z "$DIRENV_BIN" ]; then
  echo "error: pass the upstream direnv binary or set DIRENV_UPSTREAM_BIN" >&2
  echo "       build it with: (cd upstream && CGO_ENABLED=0 go build -o /tmp/opencode/direnv-upstream .)" >&2
  exit 2
fi
DIRENV_BIN=$(realpath "$DIRENV_BIN")
[ -x "$DIRENV_BIN" ] || { echo "error: $DIRENV_BIN is not executable" >&2; exit 2; }
for tool in python3 grep realpath mktemp seq; do
  command -v "$tool" >/dev/null || { echo "error: $tool is required" >&2; exit 2; }
done
ROOT=$(cd "$(dirname "$0")/.." && pwd)
RC_SRC="$ROOT/upstream/internal/cmd/rc.go"
[ -f "$RC_SRC" ] || { echo "error: upstream sources not found; clone direnv into upstream/" >&2; exit 2; }

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
FAILURES=0
pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; FAILURES=$((FAILURES + 1)); }

echo "=== PART A: upstream sources ==="
if grep -q 'strings.HasPrefix(path, prefix)' "$RC_SRC"; then
  pass "rc.go uses plain strings.HasPrefix for whitelist.prefix"
else
  fail "rc.go no longer uses plain strings.HasPrefix"
fi

echo "=== PART B: real CLI with a sibling directory ==="
BASE="$WORK/tree"
mkdir -p "$BASE/work/project" "$BASE/workshop/project" "$BASE/outside/project"
mkdir -p "$WORK/home" "$WORK/config/direnv" "$WORK/data" "$WORK/cache"
for dir in "$BASE/work/project" "$BASE/workshop/project" "$BASE/outside/project"; do
  printf 'export FROM_WHITELIST=1\n' > "$dir/.envrc"
done
cat > "$WORK/config/direnv/direnv.toml" <<EOF
[whitelist]
prefix = ["$BASE/work"]
EOF
export HOME="$WORK/home" XDG_CONFIG_HOME="$WORK/config" XDG_DATA_HOME="$WORK/data"
export XDG_CACHE_HOME="$WORK/cache" TERM=dumb
export PATH="$(dirname "$DIRENV_BIN"):$PATH"

allowed_in() {
  (cd "$1" && "$DIRENV_BIN" status --json 2>/dev/null) > "$2"
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["state"]["foundRC"]["allowed"])' \
    "$2"
}

SIBLING=$(allowed_in "$BASE/workshop/project" "$WORK/sibling.json")
OUTSIDE=$(allowed_in "$BASE/outside/project" "$WORK/outside.json")
echo "whitelist.prefix = $BASE/work"
echo "sibling $BASE/workshop/project/.envrc -> allowed=$SIBLING"
echo "outside $BASE/outside/project/.envrc -> allowed=$OUTSIDE"

if [ "$SIBLING" = 0 ]; then
  pass "a sibling directory sharing the prefix is authorized without direnv allow"
else
  fail "sibling directory was not authorized (allowed=$SIBLING)"
fi
if [ "$OUTSIDE" = 1 ]; then
  pass "an unrelated directory is still blocked (control)"
else
  fail "control directory has unexpected status (allowed=$OUTSIDE)"
fi
if [ -z "$(find "$WORK/data/direnv/allow" -type f 2>/dev/null)" ]; then
  pass "no authorization file was created for the sibling"
else
  fail "an allow file was created unexpectedly"
fi

echo "--- observed output (sibling) ---"
cat "$WORK/sibling.json"
echo "--- summary ---"
if [ "$FAILURES" -eq 0 ]; then
  echo "all checks passed for $DIRENV_BIN (weakness reproduced)"
  exit 0
fi
echo "$FAILURES check(s) failed for $DIRENV_BIN"
exit 1
