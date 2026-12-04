# Benchmark comparison: upstream direnv vs `next`

**Date:** 2026-12-03
**Reference:** upstream direnv at tag `v2.38.2`, built from the read-only
`upstream/` clone with `CGO_ENABLED=0 go build` (static Go binary).
**Clone:** `next` at `af6354e` (clean working tree).
**Method:** `tools/benchmark.sh`, 20 runs per measurement, min / median / max
in milliseconds, no runs discarded. Both were measured back to back on the
same machine with the same scratch layout. The tool's startup-floor table only
applies to the Python clone, so the upstream `version` row was timed with the
same `EPOCHREALTIME` loop the script uses.

![Median latency, upstream vs next](benchmark-upstream-vs-next.svg)

## Environment

- Linux 7.2.15-4-omarchy, x86_64
- bash 5.3.20, Python 3.14.8, xonsh 0.24.2
- Go 1.27.4 for the reference build; both binaries report version 2.38.2

## Scenarios

The scenarios are the ones defined by `tools/benchmark.sh`: `version` is the
launcher/interpreter startup floor, A is no `.envrc` and no state, B an
authorized first load, C an unauthorized `.envrc`, D state loaded, D2 a
subdirectory of a loaded project, and E an unload. See
`benchmark-main-vs-next.md` for the scenario table.

## Omarchy (native Linux)

Values are `min / median / max` in ms. The ratio uses the medians.

| Scenario | upstream (Go) | next (Python) | next / upstream |
| --- | ---: | ---: | ---: |
| `version` | 1 / 1 / 1 | 8 / 9 / 9 | 9x |
| A | 1 / 1 / 1 | 9 / 10 / 10 | 10x |
| B | 10 / 11 / 11 | 76 / 77 / 78 | 7x |
| C | 1 / 1 / 1 | 18 / 19 / 19 | 19x |
| D | 1 / 1 / 1 | 18 / 18 / 19 | 18x |
| D2 | 1 / 1 / 1 | 18 / 18 / 19 | 18x |
| E | 1 / 1 / 1 | 18 / 18 / 19 | 18x |

## Interpretation

- The native binary sits at the 1 ms measurement floor for every path that
  does not load state; those ratios are therefore lower bounds.
- The clone's fixed cost is the Python interpreter plus the module import
  (~9 ms), which explains the roughly 9-19x gap on A, C, D, D2 and E.
- A first load costs 11 ms upstream and 77 ms in the clone. Both evaluate the
  same `stdlib.sh`, so the extra ~66 ms is the interpreter and the additional
  Bash process work in the clone.
- The chart plots medians with a linear 0-80 ms scale; the 1 ms upstream bars
  are only a few pixels tall, but their values are printed above each bar.

## Reproduce

```bash
(cd upstream && CGO_ENABLED=0 go build -o /tmp/direnv-upstream .)
tools/benchmark.sh -n 20
DIRENV_BIN=/tmp/direnv-upstream tools/benchmark.sh -n 20
```

The reference binary is built outside the repository. See `../BASELINE.md` for
the earlier reference runs and the frozen performance targets.
