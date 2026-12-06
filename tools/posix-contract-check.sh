#!/usr/bin/env bash
# Run only the cross-runtime contract scenarios.
#
# Usage:
#   tools/posix-contract-check.sh
#
# Set DIRENV_POSIX_SH to diagnose a different POSIX sh implementation. The
# scenarios run through the export CLI for both the Bash and POSIX runtimes.
# A multi-call binary must be exposed as one executable named "sh":
#   mkdir -p /tmp/busybox-sh && ln -s /usr/bin/busybox /tmp/busybox-sh/sh
#   DIRENV_POSIX_SH=/tmp/busybox-sh/sh tools/posix-contract-check.sh
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"

python3 -m unittest tests.test_posix_contract -v
