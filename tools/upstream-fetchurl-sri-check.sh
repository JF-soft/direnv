#!/usr/bin/env bash
# Upstream bug candidate: fetchurl accepts SHA-384/SHA-512 integrity strings
# but always hashes with SHA-256, so the content-address lookup can never hit.
# Verified against upstream direnv v2.38.2.
#
# Usage:
#   tools/upstream-fetchurl-sri-check.sh [PATH_TO_UPSTREAM_DIRENV]
#   DIRENV_UPSTREAM_BIN=/path/to/direnv tools/upstream-fetchurl-sri-check.sh
#
# Build the reference with:
#   (cd upstream && CGO_ENABLED=0 go build -o /tmp/opencode/direnv-upstream .)
#
# PART A inspects the upstream sources; PART B drives the real CLI against a
# local HTTP server with a SHA-512 integrity string.
#
# Exit 0: the weakness was reproduced for the tested binary.
# Exit 1: one or more checks failed (for example, upstream has fixed it).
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
for tool in python3 grep realpath mktemp; do
  command -v "$tool" >/dev/null || { echo "error: $tool is required" >&2; exit 2; }
done
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CMD_SRC="$ROOT/upstream/internal/cmd/cmd_fetchurl.go"
SRI_SRC="$ROOT/upstream/pkg/sri/parse.go"
[ -f "$CMD_SRC" ] && [ -f "$SRI_SRC" ] || { echo "error: upstream sources not found; clone direnv into upstream/" >&2; exit 2; }

WORK=$(mktemp -d)
SERVER_PID=""
trap 'if [ -n "$SERVER_PID" ]; then kill "$SERVER_PID" 2>/dev/null || true; fi; rm -rf "$WORK"' EXIT
FAILURES=0
pass() { echo "PASS: $1"; }
fail() { echo "FAIL: $1"; FAILURES=$((FAILURES + 1)); }

echo "=== PART A: upstream sources ==="
if grep -q 'case string(SHA512):' "$SRI_SRC"; then
  pass "pkg/sri/parse.go accepts sha512"
else
  fail "pkg/sri/parse.go does not accept sha512"
fi
if grep -q 'algo = sri.SHA256' "$CMD_SRC"; then
  pass "cmd_fetchurl.go hardcodes the writer algorithm to SHA256"
else
  fail "cmd_fetchurl.go no longer hardcodes SHA256"
fi
if grep -q 'casPath(casDir, calculatedHash)' "$CMD_SRC"; then
  pass "CAS path is derived from the calculated hash, not the requested one"
else
  fail "CAS path derivation has changed"
fi

echo "=== PART B: real CLI with a SHA-512 integrity ==="
mkdir -p "$WORK/www" "$WORK/home" "$WORK/config" "$WORK/data" "$WORK/cache"
printf 'direnv fetchurl SRI verification payload\n' > "$WORK/www/payload.sh"
INTEGRITY=$(python3 -c 'import base64,hashlib,sys; print("sha512-"+base64.b64encode(hashlib.sha512(open(sys.argv[1],"rb").read()).digest()).decode("ascii"))' "$WORK/www/payload.sh")
HEX512=$(python3 -c 'import hashlib,sys; print(hashlib.sha512(open(sys.argv[1],"rb").read()).hexdigest())' "$WORK/www/payload.sh")

cat > "$WORK/server.py" <<'PY'
import http.server
import sys

class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = open(sys.argv[2], "rb").read()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
open(sys.argv[1], "w").write(str(server.server_address[1]))
server.serve_forever()
PY
python3 "$WORK/server.py" "$WORK/port" "$WORK/www/payload.sh" >/dev/null 2>&1 &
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

FIRST=$("$DIRENV_BIN" fetchurl "http://127.0.0.1:$PORT/payload.sh" "$INTEGRITY" 2>&1)
FIRST_RC=$?
SECOND=$("$DIRENV_BIN" fetchurl "http://127.0.0.1:$PORT/payload.sh" "$INTEGRITY" 2>&1)
SECOND_RC=$?

if [ "$FIRST_RC" -ne 0 ]; then
  pass "sha512 integrity is rejected by a SHA-256-only hash"
else
  fail "sha512 integrity unexpectedly succeeded"
fi
case "$FIRST" in
  *"hash mismatch"*"but got 'sha256-"*) pass "error compares sha512 against a sha256 value" ;;
  *) fail "unexpected error text: $FIRST" ;;
esac
if [ "$SECOND_RC" -ne 0 ]; then
  pass "the content-address lookup never hits for a sha512 name"
else
  fail "sha512 name unexpectedly hit the CAS cache"
fi
if [ -e "$WORK/cache/cas/$HEX512" ]; then
  fail "a sha512-named CAS entry was created"
else
  pass "no sha512-named CAS entry exists"
fi

echo "--- observed output ---"
printf '%s\n' "$FIRST"
echo "--- summary ---"
if [ "$FAILURES" -eq 0 ]; then
  echo "all checks passed for $DIRENV_BIN (weakness reproduced)"
  exit 0
fi
echo "$FAILURES check(s) failed for $DIRENV_BIN"
exit 1
