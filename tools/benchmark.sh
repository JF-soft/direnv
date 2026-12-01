#!/usr/bin/env bash
# Reproducible benchmark for the direnv clone.
#
# Usage:
#   tools/benchmark.sh [options]
#
# Options:
#   -n, --runs N        runs per measurement (default: 20)
#   -r, --reference P   also measure the direnv binary at P (timing reference)
#   -x, --xonsh         also measure cd latency with the xonsh hook
#   -w, --workdir DIR   scratch directory (default: mktemp -d)
#       --keep          keep the scratch directory
#   -h, --help          show this help
#
# The script never modifies the repository. It creates a temporary project
# with an authorized .envrc, an unauthorized copy, and two directories outside
# any .envrc hierarchy. All XDG directories point inside the scratch tree, so
# the user's direnv data and configuration are not touched.
#
# Run it from an MSYS2 `msys` shell on Windows, or from Linux. The output is a
# set of Markdown tables (startup floor, export scenarios, xonsh cd latency)
# ready to paste into BASELINE.md. See docs/issues-benchmarks.md for the
# scenarios and the acceptance criteria.

set -euo pipefail
export LC_ALL=C

ROOT=$(cd "$(dirname "$0")/.." && pwd)
TOOL=${DIRENV_BIN:-$ROOT/bin/direnv}
RUNS=20
REFERENCE=""
XONSH=0
WORKDIR=""
KEEP=0

usage() {
  awk 'NR > 1 && /^#/ {sub(/^# ?/, ""); print; next} NR > 1 {exit}' "$0"
}

die() {
  echo "error: $*" >&2
  exit 1
}

while [ $# -gt 0 ]; do
  case "$1" in
    -n|--runs)
      RUNS=${2:-}
      [ -n "$RUNS" ] || die "$1 needs a value"
      shift 2
      ;;
    -r|--reference)
      REFERENCE=${2:-}
      [ -n "$REFERENCE" ] || die "$1 needs a value"
      shift 2
      ;;
    -x|--xonsh)
      XONSH=1
      shift
      ;;
    -w|--workdir)
      WORKDIR=${2:-}
      [ -n "$WORKDIR" ] || die "$1 needs a value"
      shift 2
      ;;
    --keep)
      KEEP=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "unknown option: $1 (try --help)"
      ;;
  esac
done

case "$RUNS" in
  ''|*[!0-9]*) die "--runs must be a positive integer" ;;
esac
[ "$RUNS" -gt 0 ] || die "--runs must be a positive integer"

[ -x "$TOOL" ] || die "'$TOOL' is not executable; set DIRENV_BIN"
if [ -n "$REFERENCE" ]; then
  [ -x "$REFERENCE" ] || die "'$REFERENCE' is not executable"
fi

if [ -z "$WORKDIR" ]; then
  WORKDIR=$(mktemp -d "${TMPDIR:-/tmp}/direnv-bench.XXXXXX")
else
  mkdir -p "$WORKDIR"
  WORKDIR=$(cd "$WORKDIR" && pwd)
fi
WORKDIR=$(cd "$WORKDIR" && pwd)
RESULTS="$WORKDIR/results"
mkdir -p "$WORKDIR/project/sub" "$WORKDIR/unauthorized" \
         "$WORKDIR/outside1" "$WORKDIR/outside2" \
         "$WORKDIR/xdg/data" "$WORKDIR/xdg/config" "$WORKDIR/xdg/cache" \
         "$RESULTS"

cleanup() {
  if [ "$KEEP" -eq 0 ]; then
    rm -rf "$WORKDIR"
  else
    echo "scratch directory kept at $WORKDIR" >&2
  fi
}
trap cleanup EXIT

export XDG_DATA_HOME="$WORKDIR/xdg/data"
export XDG_CONFIG_HOME="$WORKDIR/xdg/config"
export XDG_CACHE_HOME="$WORKDIR/xdg/cache"
unset DIRENV_DIFF DIRENV_FILE DIRENV_WATCHES DIRENV_DIR DIRENV_REQUIRED \
      DIRENV_DUMP_FILE_PATH FOO

printf 'export FOO=bar\n' >"$WORKDIR/project/.envrc"
printf 'export FOO=bar\n' >"$WORKDIR/unauthorized/.envrc"

bench() {
  local n=$1
  shift
  local i s e
  local -a t=()
  for ((i = 0; i < n; i++)); do
    s=${EPOCHREALTIME//[.,]/}
    "$@" >/dev/null 2>&1 || true
    e=${EPOCHREALTIME//[.,]/}
    t+=($(( (e - s) / 1000 )))
  done
  printf '%s\n' "${t[@]}" | sort -n |
    awk '{a[NR]=$1} END {printf "%d\t%d\t%d\n", a[1], a[int((NR+1)/2)], a[NR]}'
}

# True when the clone under test is a Python script (the startup floor only
# applies to it, not to the compiled reference).
is_python_script() {
  [ "$(head -c 2 "$TOOL" 2>/dev/null)" = "#!" ]
}

# The implementation source measured by the compile row: bin/direnv is a
# launcher importing lib/direnv_mod.py (so Python reuses its .pyc); compiling
# the launcher itself would measure nothing. Falls back to the tool itself
# for the single-file layout.
find_impl_source() {
  local here
  here=$(dirname "$(realpath "$TOOL")")
  local candidate
  for candidate in \
    "$here/direnv_mod.py" \
    "$here/../lib/direnv_mod.py" \
    "$here/../lib/direnv/direnv_mod.py"
  do
    if [ -f "$candidate" ]; then
      printf '%s' "$candidate"
      return 0
    fi
  done
  printf '%s' "$TOOL"
}

IMPL_SOURCE=$(find_impl_source)

# Measure the interpreter/import floor of the clone. Results go to
# $RESULTS/floor/<row> as "min<TAB>median<TAB>max".
run_startup_floor() {
  local dir="$RESULTS/floor"
  mkdir -p "$dir"

  bench "$RUNS" bash -c : >"$dir/bash"
  bench "$RUNS" python3 -c pass >"$dir/python"
  bench "$RUNS" python3 -c \
    'import base64, hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, time, zlib
from dataclasses import dataclass
from typing import Optional' >"$dir/imports"
  bench "$RUNS" python3 -c \
    'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], "exec")' \
    "$IMPL_SOURCE" >"$dir/compile"
  bench "$RUNS" python3 "$TOOL" version >"$dir/python-tool"
  bench "$RUNS" "$TOOL" version >"$dir/tool"
}

print_startup_floor() {
  is_python_script || return 0
  echo "## startup floor (ms, min / median / max)"
  echo
  echo "| Command | min | median | max |"
  echo "| --- | ---: | ---: | ---: |"
  local label file
  while IFS='|' read -r label file; do
    if [ -s "$RESULTS/floor/$file" ]; then
      printf '| %s | %s |\n' "$label" \
        "$(awk -F'\t' '{printf "%d | %d | %d", $1, $2, $3}' \
             "$RESULTS/floor/$file")"
    fi
  done <<'EOF'
`bash -c :`|bash
`python3 -c pass`|python
`python3 -c "import ..."` (the modules direnv_mod imported eagerly before #21)|imports
`python3 -c "compile(...)"` (the implementation source only)|compile
`python3 <clone> version`|python-tool
`direnv version` (through the shebang)|tool
EOF
  echo
}

# Load the .envrc into the current (sub)shell and keep only its state: the
# native Windows reference rewrites PATH to Windows form, which would break
# the helpers below (sort, awk). The scenarios that need state only use the
# DIRENV_* variables, so restoring PATH does not change what is measured.
load_state() {
  local tool=$1
  local saved_path=$PATH
  eval "$("$tool" export bash 2>/dev/null)" 2>/dev/null || true
  export PATH="$saved_path"
  [ -n "${DIRENV_DIFF:-}" ] ||
    die "'$tool export bash' did not load state; cannot measure scenario D"
}

# Run the six export scenarios for one tool. Results go to
# $RESULTS/<name>/<scenario> as "min<TAB>median<TAB>max".
run_export_scenarios() {
  local name=$1
  local tool=$2
  local dir="$RESULTS/$name"
  mkdir -p "$dir"

  if ! (cd "$WORKDIR/project" && "$tool" allow >/dev/null 2>&1); then
    die "'$tool allow' failed; cannot set up the authorized .envrc"
  fi

  (cd "$WORKDIR/outside1" && bench "$RUNS" "$tool" export json) \
    >"$dir/A"
  (cd "$WORKDIR/project" && bench "$RUNS" "$tool" export json) \
    >"$dir/B"
  (cd "$WORKDIR/unauthorized" && bench "$RUNS" "$tool" export json) \
    >"$dir/C"
  (
    cd "$WORKDIR/project"
    load_state "$tool"
    bench "$RUNS" "$tool" export json
  ) >"$dir/D"
  (
    cd "$WORKDIR/project"
    load_state "$tool"
    cd "$WORKDIR/project/sub"
    bench "$RUNS" "$tool" export json
  ) >"$dir/D2"
  (
    cd "$WORKDIR/project"
    load_state "$tool"
    cd "$WORKDIR/outside1"
    bench "$RUNS" "$tool" export json
  ) >"$dir/E"
}

format_row() {
  local file=$1
  if [ ! -s "$file" ]; then
    printf '%s' "-"
  else
    awk -F'\t' '{printf "%d / %d / %d", $1, $2, $3}' "$file"
  fi
}

print_environment() {
  echo "## Environment"
  echo
  echo "- date: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  echo "- system: $(uname -srm)"
  echo "- bash: $(bash --version | head -1)"
  echo "- python: $(python3 --version 2>&1)"
  echo "- clone: $TOOL ($("$TOOL" version 2>/dev/null | head -1))"
  if [ -n "$REFERENCE" ]; then
    echo "- reference: $REFERENCE ($("$REFERENCE" version 2>/dev/null | head -1))"
  fi
  if command -v xonsh >/dev/null 2>&1; then
    echo "- xonsh: $(xonsh --version 2>&1 | head -1)"
  fi
  echo "- runs per measurement: $RUNS"
  echo
}

print_export_table() {
  echo "## export (ms, min / median / max)"
  echo
  if [ -n "$REFERENCE" ]; then
    printf '| Scenario | clone | %s |\n' "$(basename "$REFERENCE")"
    echo "| --- | ---: | ---: |"
  else
    echo "| Scenario | clone |"
    echo "| --- | ---: |"
  fi
  local label file
  while IFS='|' read -r label file; do
    if [ -n "$REFERENCE" ]; then
      printf '| %s | %s | %s |\n' "$label" \
        "$(format_row "$RESULTS/clone/$file")" \
        "$(format_row "$RESULTS/reference/$file")"
    else
      printf '| %s | %s |\n' "$label" \
        "$(format_row "$RESULTS/clone/$file")"
    fi
  done <<'EOF'
A: no `.envrc`, no state|A
B: authorized `.envrc`, first load|B
C: unauthorized `.envrc`|C
D: unchanged `.envrc`, state loaded|D
D2: inherited `.envrc` from a subdirectory|D2
E: unload|E
EOF
  echo
}

run_xonsh_benchmark() {
  if ! command -v xonsh >/dev/null 2>&1; then
    echo "xonsh not found; skipping the xonsh benchmark" >&2
    return
  fi

  local script="$WORKDIR/bench.xsh"
  local first="$WORKDIR/first.xsh"
  local out="$WORKDIR/xonsh.out"
  local err="$WORKDIR/xonsh.err"
  export BENCH_TOOL="$TOOL" BENCH_BASE="$WORKDIR/project" \
         BENCH_OUT1="$WORKDIR/outside1" BENCH_OUT2="$WORKDIR/outside2" \
         BENCH_RUNS="$RUNS"
  cat >"$script" <<'EOF'
import os
import subprocess
import time

tool = os.environ["BENCH_TOOL"]
execx(subprocess.check_output([tool, "hook", "xonsh"], text=True))

BASE = os.environ["BENCH_BASE"]
OUT1 = os.environ["BENCH_OUT1"]
OUT2 = os.environ["BENCH_OUT2"]
N = int(os.environ["BENCH_RUNS"])


def stats(values):
    values.sort()
    return values[0], values[(len(values) - 1) // 2], values[-1]


def bench(src, dst, label):
    times = []
    cd @(src)
    for _ in range(N):
        t0 = time.perf_counter()
        cd @(dst)
        times.append((time.perf_counter() - t0) * 1000)
        cd @(src)
    lo, mid, hi = stats(times)
    print(f"XONSH\t{label}\t{lo:.0f}\t{mid:.0f}\t{hi:.0f}")


bench(OUT1, BASE, "enter project (load)")
bench(BASE, OUT1, "leave project (unload)")
bench(BASE + "/sub", BASE, "warm project subdir")
bench(OUT1, OUT2, "no .envrc")
EOF

  cat >"$first" <<'EOF'
import os
import subprocess
import time

tool = os.environ["BENCH_TOOL"]
execx(subprocess.check_output([tool, "hook", "xonsh"], text=True))

t0 = time.perf_counter()
cd @(os.environ["BENCH_BASE"])
print(f"{(time.perf_counter() - t0) * 1000:.3f}")
EOF

  echo "## xonsh cd latency (ms, min / median / max)"
  echo
  echo "| Transition | clone |"
  echo "| --- | ---: |"

  # Warm transitions: one xonsh process, N runs per transition.
  if ! (cd "$WORKDIR/outside1" &&
        DIRENV_LOG_FORMAT= xonsh "$script" >"$out" 2>"$err"); then
    echo "xonsh benchmark failed:" >&2
    cat "$err" >&2
    die "cannot measure xonsh cd latency"
  fi
  awk -F'\t' '$1 == "XONSH" {printf "| %s | %d / %d / %d |\n", $2, $3, $4, $5}' \
    "$out"

  # First cd after shell startup: N separate xonsh processes, one sample each.
  # The hook runs once at startup in OUT1 (no .envrc), then the measured cd
  # loads the project.
  local i value
  local -a first_times=()
  for ((i = 0; i < RUNS; i++)); do
    if ! value=$(cd "$WORKDIR/outside1" &&
                 DIRENV_LOG_FORMAT= xonsh "$first" 2>/dev/null | tail -1); then
      die "the first-cd xonsh run failed"
    fi
    [ -n "$value" ] || die "the first-cd xonsh run produced no sample"
    first_times+=("$value")
  done
  printf '| first cd after shell startup (load) | %s |\n' \
    "$(printf '%s\n' "${first_times[@]}" | sort -n |
       awk '{a[NR]=$1} END {printf "%d / %d / %d", a[1], a[int((NR+1)/2)], a[NR]}')"
  echo
}

print_environment
run_startup_floor
run_export_scenarios clone "$TOOL"
if [ -n "$REFERENCE" ]; then
  run_export_scenarios reference "$REFERENCE"
fi
print_startup_floor
print_export_table
if [ "$XONSH" -eq 1 ]; then
  run_xonsh_benchmark
fi
