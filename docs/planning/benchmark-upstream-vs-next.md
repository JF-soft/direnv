# Benchmark comparison: upstream direnv vs final `next`

**Date:** 2026-12-04
**Reference:** upstream direnv at tag `v2.38.2`, built from the read-only
`upstream/` clone with `CGO_ENABLED=0 go build` (static Go binary).
**Clone:** `next` at `da40bc6`, with the file-based watch/dump protocol, the
review fixes and the ported escaping fixes.
**Method:** `tools/benchmark.sh -n 20 -r /tmp/opencode/direnv-upstream`, back to
back on the same machine with the same scratch layout; no run was discarded.
POSIX mode used `DIRENV_RUNTIME=posix DIRENV_POSIX_SH=/usr/bin/dash`. The
`version` floor was timed separately because `-r` compares export scenarios
only.

![Median latency, upstream direnv vs final next](benchmark-upstream-vs-next.svg)

## Environment

- Linux 7.2.15-4-omarchy, x86_64
- bash 5.3.20, dash 0.5.13.4, Python 3.14.8
- Go 1.27.4 for the reference build; both binaries report version 2.38.2

## Scenarios

| Scenario | Meaning |
| --- | --- |
| `version` | launcher/interpreter startup floor (timed separately) |
| A | no `.envrc`, no state |
| B | authorized `.envrc`, first load |
| C | unauthorized `.envrc` |
| D | unchanged `.envrc`, state loaded |
| D2 | subdirectory of a loaded project |
| E | unload |

## Bash runtime

Values are `min / median / max` in milliseconds; the ratio uses medians.

| Scenario | upstream (Go) | final `next` | next / upstream |
| --- | ---: | ---: | ---: |
| `version` | 1 / 1 / 1 | 8 / 8 / 8 | 8x |
| A | 0 / 1 / 1 | 13 / 13 / 14 | 13x |
| B | 10 / 11 / 11 | 45 / 45 / 46 | 4x |
| C | 1 / 1 / 1 | 19 / 20 / 21 | 20x |
| D | 1 / 1 / 1 | 19 / 19 / 20 | 19x |
| D2 | 1 / 1 / 1 | 19 / 19 / 20 | 19x |
| E | 1 / 1 / 1 | 19 / 19 / 20 | 19x |

## POSIX runtime (dash)

| Scenario | upstream (Go) | final `next` | next / upstream |
| --- | ---: | ---: | ---: |
| `version` | 1 / 1 / 1 | 8 / 8 / 9 | 8x |
| A | 1 / 1 / 1 | 12 / 13 / 14 | 13x |
| B | 10 / 11 / 11 | 42 / 43 / 43 | 4x |
| C | 1 / 1 / 1 | 19 / 19 / 21 | 19x |
| D | 1 / 1 / 1 | 19 / 19 / 21 | 19x |
| D2 | 1 / 1 / 1 | 19 / 20 / 20 | 20x |
| E | 1 / 1 / 1 | 19 / 20 / 21 | 20x |

## Interpretation

- The native binary sits at the 1 ms timer floor on every path without state,
  so those ratios are lower bounds.
- The clone's fixed cost is the Python interpreter plus the module import
  (~8 ms), which explains the 8-20x gap on `version`, A, C, D, D2 and E.
- A first load costs 11 ms upstream and 45 ms (Bash) or 43 ms (POSIX) in the
  clone, about 4x. Upstream also starts `direnv watch` and `direnv dump json`,
  but they are Go processes at the 1 ms floor; their cost is large only on
  MSYS2.
- The chart plots medians with a linear scale; the 1 ms upstream bars are only
  a few pixels tall, but their values are printed above each bar.

## Reproduce

```bash
(cd upstream && CGO_ENABLED=0 go build -o /tmp/opencode/direnv-upstream .)
tools/benchmark.sh -n 20 -r /tmp/opencode/direnv-upstream
DIRENV_RUNTIME=posix DIRENV_POSIX_SH=/usr/bin/dash \
  tools/benchmark.sh -n 20 -r /tmp/opencode/direnv-upstream

python3 tools/benchmark-chart.py \
  docs/planning/benchmark-upstream-vs-next.json \
  docs/planning/benchmark-upstream-vs-next.svg
```

See `../BASELINE.md` for the full history of earlier measurements.
