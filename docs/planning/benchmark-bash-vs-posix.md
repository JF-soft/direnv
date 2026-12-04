# Benchmark comparison: Bash runtime vs POSIX runtime

**Date:** 2026-12-04
**Clone:** `v2.38.2-13` (merge commit `27d00b7`)
**Method:** `tools/benchmark.sh -n 20`, min / median / max in milliseconds, no
runs discarded. Each platform pair was measured back to back with the same
checkout, scratch layout and Python; only `DIRENV_RUNTIME` and
`DIRENV_POSIX_SH` change. On Windows the benchmark ran from an `msys` shell
(`MSYSTEM=MSYS`), not from Git Bash.

![Median latency, Bash vs POSIX](benchmark-bash-vs-posix.svg)

## Environment

- MSYS2 `msys`: `MSYS_NT-10.0-26300 3.6.12-50c44b7c.x86_64`, GNU bash
  5.3.20, Python 3.14.10, xonsh 0.25.0.
- WSL2 Arch Linux, native filesystem: Linux
  `6.18.58.1-microsoft-standard-WSL2`, GNU bash 5.3.20, Python 3.14.10,
  Dash 0.5.13.5.
- The first WSL2 POSIX run produced a negative minimum in scenario B from a
  clock adjustment during the run; it was repeated and the clean run is
  reported below.

## Scenarios

`version` is the launcher/interpreter startup floor. A is no `.envrc` and no
state, B an authorized first load, C an unauthorized `.envrc`, D state loaded,
D2 a subdirectory of a loaded project, and E an unload. See
`benchmark-main-vs-next.md` for the definitions.

## MSYS2 `msys`

Values are `min / median / max` in ms. Delta is `posix - bash` on the median.

| Scenario | bash | posix | Delta |
| --- | ---: | ---: | ---: |
| `version` | 61 / 64 / 82 | 64 / 67 / 75 | +3 |
| A | 83 / 89 / 109 | 85 / 93 / 111 | +4 |
| B | 587 / 631 / 672 | 272 / 283 / 305 | -348 |
| C | 110 / 117 / 127 | 107 / 120 / 134 | +3 |
| D | 108 / 114 / 121 | 108 / 114 / 153 | 0 |
| D2 | 109 / 117 / 127 | 111 / 119 / 134 | +2 |
| E | 110 / 116 / 130 | 109 / 117 / 142 | +1 |

## WSL2 Arch Linux (native filesystem)

| Scenario | bash | posix | Delta |
| --- | ---: | ---: | ---: |
| `version` | 12 / 13 / 15 | 12 / 14 / 19 | +1 |
| A | 18 / 20 / 22 | 18 / 20 / 24 | 0 |
| B | 114 / 126 / 164 | 59 / 66 / 79 | -60 |
| C | 27 / 29 / 35 | 25 / 28 / 35 | -1 |
| D | 26 / 29 / 32 | 26 / 29 / 38 | 0 |
| D2 | 26 / 28 / 31 | 25 / 28 / 31 | 0 |
| E | 26 / 29 / 33 | 25 / 28 / 31 | -1 |

## Interpretation

- Startup and the paths that do not load state are effectively unchanged
  (+1 to +4 ms). Both runtimes pay the same Python import floor, and the
  POSIX adapter is resolved lazily only when selected.
- The first load is where the difference appears: 631 to 283 ms on MSYS2
  (-55%) and 126 to 66 ms on WSL2 (-48%). `stdlib_posix.sh` currently defines
  19 helpers against 57 in the upstream `stdlib.sh`, and the POSIX path avoids
  the Bash self-path substitution and Bash-specific quoting. This is a
  property of the **first slice**, not of POSIX in general: porting the
  remaining helpers will narrow the gap.
- Both runtimes meet the existing gates (< 250 ms for A, D, D2 and E; < 1 s
  for B) on both platforms.
- The chart plots medians. The tables keep min and max so long-tail outliers
  stay visible. The JSON next to the SVG is the source for regenerating the
  chart when Omarchy numbers are added.

## Reproduce

```bash
# Bash runtime (default)
tools/benchmark.sh -n 20

# POSIX runtime
DIRENV_RUNTIME=posix DIRENV_POSIX_SH=/usr/bin/dash tools/benchmark.sh -n 20

# Regenerate the chart from docs/planning/benchmark-bash-vs-posix.json
python3 tools/benchmark-chart.py \
  docs/planning/benchmark-bash-vs-posix.json \
  docs/planning/benchmark-bash-vs-posix.svg
```

Omarchy measurements are pending; add a third platform entry to the JSON and
rerun the generator to extend the chart.
