# Benchmark comparison: Bash runtime vs POSIX runtime

**Date:** 2026-12-04 (second run, after the POSIX stdlib wave)
**Clone:** `next` at `6441a7a` (the code published as `v2.38.2-14`)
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
- The first WSL2 Bash run in this series had a negative minimum in scenario B
  from a clock adjustment during the run; it was repeated and the clean run is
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
| `version` | 67 / 71 / 80 | 64 / 68 / 83 | -3 |
| A | 92 / 100 / 106 | 89 / 96 / 121 | -4 |
| B | 644 / 670 / 915 | 524 / 547 / 619 | -123 |
| C | 116 / 127 / 140 | 113 / 123 / 138 | -4 |
| D | 121 / 141 / 186 | 115 / 121 / 133 | -20 |
| D2 | 118 / 129 / 156 | 111 / 117 / 128 | -12 |
| E | 117 / 125 / 156 | 110 / 124 / 156 | -1 |

## WSL2 Arch Linux (native filesystem)

| Scenario | bash | posix | Delta |
| --- | ---: | ---: | ---: |
| `version` | 12 / 13 / 15 | 13 / 14 / 16 | +1 |
| A | 18 / 20 / 26 | 18 / 20 / 25 | 0 |
| B | 115 / 131 / 164 | 111 / 115 / 123 | -16 |
| C | 26 / 29 / 36 | 27 / 30 / 36 | +1 |
| D | 26 / 28 / 33 | 27 / 33 / 37 | +5 |
| D2 | 27 / 29 / 35 | 28 / 36 / 42 | +7 |
| E | 25 / 29 / 33 | 28 / 33 / 40 | +4 |

## Interpretation

- The first POSIX slice was markedly faster on a first load (631 to 283 ms on
  MSYS2, 126 to 66 ms on WSL2) because it sourced an Envrc directly from a
  small library. With the compatibility wave, `source_env` now performs the
  same watch registration as upstream and the library grew from 19 to 22
  helpers, so the gap narrowed to 670 to 547 ms on MSYS2 and 131 to 115 ms on
  WSL2. Adding the remaining contract helpers would narrow it further.
- Paths that do not load state stay within a few milliseconds of each other.
  On WSL2, the extra `watch` subprocess makes D, D2 and E slightly slower
  under POSIX; on MSYS2 they remain marginally faster.
- Both runtimes still meet the existing gates (< 250 ms for A, D, D2 and E;
  < 1 s for B) on both platforms.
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
