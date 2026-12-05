#!/usr/bin/env bash
# Upstream bug candidate: `direnv fetchurl` uses http.Get with no timeout, so
# a server that accepts the connection but never answers hangs the .envrc.
# Verified against upstream direnv v2.38.2.
#
# Usage:
#   tools/upstream-fetchurl-timeout-check.sh [PATH_TO_UPSTREAM_DIRENV]
#   DIRENV_UPSTREAM_BIN=/path/to/direnv tools/upstream-fetchurl-timeout-check.sh
#
# Build the reference with:
#   (cd upstream && CGO_ENABLED=0 go build -o /tmp/opencode/direnv-upstream .)
#
# PART A inspects the upstream sources; PART B points the real CLI at a local
# server that never responds and bounds the call with the external `timeout`.
#
# Exit 0: the weakness was reproduced for the tested binary.
# Exit 1: one or more checks failed (for example, upstream added a timeout).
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
for tool in python3 grep realpath mktemp timeout seq; do
  command -v "$tool" >/dev/null || { echo "error: $tool is required" >&2; exit 2; }
done
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CMD_SRC="$ROOT/upstream/internal/cmd/cmd_fetchurl.go"
[ -f "$CMD_SRC" ] || { echo "error: upstream sources not found; clone direnv into upstream/" >&2; exit 2; }

WORK=$(mktemp -d)
SERVER_PID=""
trap 'if [ -n "$SERVER_PID" ]; then kill "$SERVER_PID" 2>/dev/null || true; fi; rm -rf "$WORK"' EXIT
FAILURES=0
pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; FAILURES=$((FAILURES + 1)); }

echo "=== PART A: upstream sources ==="
if grep -q 'http.Get(url)' "$CMD_SRC"; then
  pass "cmd_fetchurl.go uses http.Get"
else
  fail "cmd_fetchurl.go no longer uses http.Get"
fi
if grep -q 'Timeout' "$CMD_SRC"; then
  fail "cmd_fetchurl.go mentions a Timeout; re-check the source"
else
  pass "cmd_fetchurl.go sets no HTTP timeout"
fi

echo "=== PART B: real CLI against a silent server ==="
mkdir -p "$WORK/home" "$WORK/config" "$WORK/data" "$WORK/cache"
cat > "$WORK/hang.py" <<'PY'
import http.server
import sys

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        # Accept the request, then never send a response.
        import time
        time.sleep(30)

    def log_message(self, *args):
        pass

server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
open(sys.argv[1], "w").write(str(server.server_address[1]))
server.serve_forever()
PY
python3 "$WORK/hang.py" "$WORK/port" >/dev/null 2>&1 &
SERVER_PID=$!
for _ in $(seq 1 50); do
  [ -s "$WORK/port" ] && break
  sleep 0.1
done
[ -s "$WORK/port" ] || { echo "error: local HTTP server did not start" >&2; exit 2; }
PORT=$(cat "$WORK/port")
export HOME="$WORK/home" XDG_CONFIG_HOME="$WORK/config" XDG_DATA_HOME="$WORK/data"
export XDG_CACHE_HOME="$WORK/cache" TERM=dumb
export PATH="$(dirname "$DIRENV_BIN"):$PATH"

OUTPUT=$(timeout --kill-after=1 3 "$DIRENV_BIN" fetchurl "http://127.0.0.1:$PORT/never" 2>&1)
RC=$?
if [ "$RC" -eq 124 ]; then
  pass "fetchurl was still waiting after 3 seconds (no internal timeout)"
else
  fail "fetchurl returned without a timeout (rc=$RC): $OUTPUT"
fi

echo "--- observed output (rc=$RC) ---"
printf '%s\n' "$OUTPUT"
echo "--- summary ---"
if [ "$FAILURES" -eq 0 ]; then
  echo "all checks passed for $DIRENV_BIN (weakness reproduced)"
  exit 0
fi
echo "$FAILURES check(s) failed for $DIRENV_BIN"
exit 1
