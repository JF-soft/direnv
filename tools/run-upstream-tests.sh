#!/usr/bin/env bash
# Run the vendored upstream acceptance suite against a direnv binary.
#
# Usage:
#   tools/run-upstream-tests.sh [all|SHELL...]
#
# With no arguments it runs the required suites: stdlib.bash and
# direnv-test.bash. "all" runs every suite whose shell is installed
# (bash, zsh, fish, elv, tcsh, pwsh, murex); missing shells are skipped with
# a message.
#
# DIRENV_BIN overrides the binary under test (default: bin/direnv). docs/BASELINE.md
# uses this to run the same suites against the real direnv reference.
#
# The suite is copied to a temporary directory that reproduces the upstream
# repository layout: stdlib.sh, a README.md placeholder and direnv live next to
# test/. stdlib.bash sources ../stdlib.sh and its find_up test looks for
# ../README.md; direnv-test-common.sh prepends ../ to PATH.
set -euo pipefail

# MSYS2 emulates symlinks by copying the target by default, which breaks the
# upstream symlink tests: a copy keeps the target's mtime, so the
# symlink-changed watch never fires, and a copied bash cannot find its root.
# Ask for real Cygwin symlinks there; the variable is ignored on Linux.
if [ "${OSTYPE:-}" = cygwin ]; then
  export MSYS=winsymlinks:sys
fi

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

run() {
  local label=$1
  shift
  local status=0
  echo "== $label =="
  "$@" || status=$?
  if [ "$status" -ne 0 ]; then
    echo "== $label: FAILED (exit $status) ==" >&2
    exit "$status"
  fi
  echo "== $label: passed =="
}

run_stdlib() {
  run stdlib bash "$STAGE/test/stdlib.bash"
}

run_suite() {
  local suite=$1
  case "$suite" in
    bash) run bash bash "$STAGE/test/direnv-test.bash" ;;
    zsh) run zsh zsh "$STAGE/test/direnv-test.zsh" ;;
    fish) run fish fish "$STAGE/test/direnv-test.fish" ;;
    elv) run elv elvish "$STAGE/test/direnv-test.elv" ;;
    tcsh) run tcsh tcsh "$STAGE/test/direnv-test.tcsh" ;;
    ps1) run ps1 pwsh -NoProfile -File "$STAGE/test/direnv-test.ps1" ;;
    mx) run mx murex -trypipe "$STAGE/test/direnv-test.mx" ;;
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
  suites=(bash zsh fish elv tcsh ps1 mx)
else
  suites=("$@")
fi

cat <<'EOF'
== upstream acceptance suite ==
These are direnv's own tests, run unmodified against this clone. They
deliberately exercise failure paths (missing files, unauthorized .envrc,
scripts that exit non-zero), so red "direnv: ..." messages below are
expected. A suite fails only if it exits non-zero.
EOF

run_stdlib
for suite in "${suites[@]}"; do
  case "$suite" in
    bash | zsh | fish | tcsh) command_name=$suite ;;
    elv | elvish)
      suite=elv
      command_name=elvish
      ;;
    ps1 | pwsh)
      suite=ps1
      command_name=pwsh
      ;;
    mx | murex)
      suite=mx
      command_name=murex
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

echo "== upstream acceptance suite: all run suites passed =="
