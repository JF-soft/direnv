#!/usr/bin/env bash
# Run the vendored upstream acceptance suite against a direnv binary.
#
# Usage:
#   tools/run-upstream-tests.sh [all|SHELL...]
#
# With no arguments it runs the required suites: stdlib.bash and
# direnv-test.bash. "all" runs every suite whose shell is installed
# (bash, zsh, fish, elv, tcsh); missing shells are skipped with a message.
#
# DIRENV_BIN overrides the binary under test (default: bin/direnv). BASELINE.md
# uses this to run the same suites against the real direnv reference.
#
# The suite is copied to a temporary directory that reproduces the upstream
# repository layout: stdlib.sh, a README.md placeholder and direnv live next to
# test/. stdlib.bash sources ../stdlib.sh and its find_up test looks for
# ../README.md; direnv-test-common.sh prepends ../ to PATH.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
TEST_SRC="$ROOT/tests/upstream/test"
DIRENV_BIN=${DIRENV_BIN:-"$ROOT/bin/direnv"}

if [ ! -d "$TEST_SRC" ]; then
  echo "error: vendored upstream tests not found at $TEST_SRC" >&2
  echo "sync them from the tracked release (see tests/upstream/README.md)" >&2
  exit 1
fi
if [ ! -x "$DIRENV_BIN" ]; then
  echo "error: $DIRENV_BIN is not an executable direnv binary" >&2
  exit 1
fi
DIRENV_BIN=$(realpath "$DIRENV_BIN")

STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

cp -a "$TEST_SRC" "$STAGE/test"
ln -s "$ROOT/stdlib.sh" "$STAGE/stdlib.sh"
: >"$STAGE/README.md"
ln -s "$DIRENV_BIN" "$STAGE/direnv"
export PATH="$STAGE:$PATH"

run_stdlib() {
  echo "== stdlib =="
  bash "$STAGE/test/stdlib.bash"
}

run_suite() {
  local suite=$1
  echo "== $suite =="
  case "$suite" in
    bash) bash "$STAGE/test/direnv-test.bash" ;;
    zsh) zsh "$STAGE/test/direnv-test.zsh" ;;
    fish) fish "$STAGE/test/direnv-test.fish" ;;
    elv) elvish "$STAGE/test/direnv-test.elv" ;;
    tcsh) tcsh "$STAGE/test/direnv-test.tcsh" ;;
    *)
      echo "error: unknown suite '$suite'" >&2
      return 2
      ;;
  esac
}

declare -a suites
if [ $# -eq 0 ]; then
  suites=(bash)
elif [ "$1" = all ]; then
  suites=(bash zsh fish elv tcsh)
else
  suites=("$@")
fi

run_stdlib
for suite in "${suites[@]}"; do
  case "$suite" in
    bash | zsh | fish | tcsh) command_name=$suite ;;
    elv | elvish)
      suite=elv
      command_name=elvish
      ;;
    *)
      echo "error: unknown suite '$suite'" >&2
      exit 2
      ;;
  esac
  if ! command -v "$command_name" >/dev/null 2>&1; then
    echo "== $suite: skipped ($command_name not installed) =="
    continue
  fi
  run_suite "$suite"
done
