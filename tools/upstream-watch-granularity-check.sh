#!/usr/bin/env bash
# Upstream limitation candidate: Watch freshness uses integer seconds, so two
# changes to a watched file within the same second never trigger a Reload.
# Verified against upstream direnv v2.38.2 (related: #1604 closed not planned,
# #1155 open feature request for time-based reload).
#
# Usage:
#   tools/upstream-watch-granularity-check.sh [PATH_TO_UPSTREAM_DIRENV]
#   DIRENV_UPSTREAM_BIN=/path/to/direnv tools/upstream-watch-granularity-check.sh
#
# Build the reference with:
#   (cd upstream && CGO_ENABLED=0 go build -o /tmp/opencode/direnv-upstream .)
#
# PART A inspects the upstream sources; PART B records a Watch, changes the
# file while forcing the same integer mtime, and asks `export` to reload. A
# control pass bumps the mtime by two seconds and expects a reload.
#
# Exit 0: the limitation was reproduced for the tested binary.
# Exit 1: one or more checks failed (for example, upstream now detects it).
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
FT_SRC="$ROOT/upstream/internal/cmd/file_times.go"
[ -f "$FT_SRC" ] || { echo "error: upstream sources not found; clone direnv into upstream/" >&2; exit 2; }

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
FAILURES=0
pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; FAILURES=$((FAILURES + 1)); }

echo "=== PART A: upstream sources ==="
if grep -q 'stat.ModTime().Unix() != times.Modtime' "$FT_SRC"; then
  pass "file_times.go compares integer seconds"
else
  fail "file_times.go no longer compares integer seconds"
fi

echo "=== PART B: real CLI with a same-second edit ==="
mkdir -p "$WORK/home" "$WORK/config" "$WORK/data" "$WORK/cache" "$WORK/project"
printf 'first\n' > "$WORK/project/target"
cat > "$WORK/project/.envrc" <<'EOF'
watch_file target
export VALUE=$(cat target)
EOF
export HOME="$WORK/home" XDG_CONFIG_HOME="$WORK/config" XDG_DATA_HOME="$WORK/data"
export XDG_CACHE_HOME="$WORK/cache" TERM=dumb
export PATH="$(dirname "$DIRENV_BIN"):$PATH"
cd "$WORK/project" || exit 2
"$DIRENV_BIN" allow >/dev/null 2>&1

INITIAL=$("$DIRENV_BIN" export json 2>"$WORK/initial.err")
python3 - "$INITIAL" > "$WORK/state.env" <<'PY'
import json
import sys

state = json.loads(sys.argv[1])
for key, value in state.items():
    if key.startswith("DIRENV_") and isinstance(value, str):
        print(f"{key}={value}")
PY
if grep -q '"VALUE": "first"' <<<"$INITIAL"; then
  pass "initial load exported VALUE=first"
else
  fail "initial load did not export VALUE=first: $INITIAL"
fi
if [ -s "$WORK/state.env" ]; then
  pass "export returned DIRENV_* state to seed the next run"
else
  fail "export returned no DIRENV_* state"
fi
set -a
# shellcheck disable=SC1090
. "$WORK/state.env"
set +a

MTIME=$(python3 -c 'import os,sys; print(int(os.stat(sys.argv[1]).st_mtime))' "$WORK/project/target")
python3 - "$WORK/project/target" "$MTIME" <<'PY'
import os
import sys

path, stamp = sys.argv[1], int(sys.argv[2])
with open(path, "w") as handle:
    handle.write("changed\n")
os.utime(path, (stamp, stamp))
PY
SAME=$("$DIRENV_BIN" export json 2>"$WORK/same.err")
if grep -q '"VALUE"' <<<"$SAME"; then
  fail "same-second change triggered a reload"
else
  pass "same-second change did not trigger a reload"
fi
if [ -s "$SAME" ]; then
  fail "unexpected export output after same-second change: $SAME"
else
  pass "export emitted no diff after the change"
fi

python3 - "$WORK/project/target" "$((MTIME + 2))" <<'PY'
import os
import sys

path, stamp = sys.argv[1], int(sys.argv[2])
os.utime(path, (stamp, stamp))
PY
LATER=$("$DIRENV_BIN" export json 2>"$WORK/later.err")
if grep -q '"VALUE": "changed"' <<<"$LATER"; then
  pass "control: a two-second mtime bump triggered the reload"
else
  fail "control: reload did not happen: $LATER / $(cat "$WORK/later.err")"
fi

echo "--- observed output (same second / control) ---"
printf 'same-second export: %s\n' "${SAME:-<empty>}"
printf 'control export: %s\n' "$LATER" | head -12
echo "--- summary ---"
if [ "$FAILURES" -eq 0 ]; then
  echo "all checks passed for $DIRENV_BIN (limitation reproduced)"
  exit 0
fi
echo "$FAILURES check(s) failed for $DIRENV_BIN"
exit 1
