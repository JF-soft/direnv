#!/usr/bin/env bash
# Run only the cross-runtime contract scenarios.
#
# Usage:
#   tools/posix-contract-check.sh
#
# Set DIRENV_POSIX_SH to diagnose a different POSIX sh implementation. The
# scenarios run through the export CLI for both the Bash and POSIX runtimes.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"

python3 -m unittest tests.test_posix_contract -v
