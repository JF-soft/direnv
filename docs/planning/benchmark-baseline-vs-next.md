# Benchmark comparison: released direnv vs final `next`

**Date:** 2026-12-04
**Baseline:** installed `direnv` 2.38.2-14 (`/usr/bin/direnv`), byte-identical
to `main` before the docs relocation.
**Clone:** `next` at `da40bc6`, with the file-based watch/dump protocol, the
review fixes and the ported escaping fixes.
**Method:** `tools/benchmark.sh -n 20 -r /usr/bin/direnv`, back to back on the
same machine with the same scratch layout; no run was discarded. POSIX mode
used `DIRENV_RUNTIME=posix DIRENV_POSIX_SH=/usr/bin/dash`. The `version` floor
was timed separately because `-r` compares export scenarios only.

![Median latency, released direnv vs final next](benchmark-baseline-vs-next.svg)

## Environment

- Linux 7.2.15-4-omarchy, x86_64
- bash 5.3.20, dash 0.5.13.4, Python 3.14.8, xonsh 0.24.2 (hook not measured)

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

Values are `min / median / max` in milliseconds.

| Scenario | baseline | final `next` | change (median) |
| --- | ---: | ---: | ---: |
| `version` | 11 / 11 / 11 | 8 / 8 / 8 | -3 ms |
| A | 18 / 18 / 19 | 13 / 13 / 14 | -5 ms |
| B | 100 / 102 / 104 | 45 / 45 / 47 | -56% |
| C | 24 / 25 / 25 | 19 / 20 / 20 | -5 ms |
| D | 24 / 25 / 26 | 19 / 19 / 20 | -6 ms |
| D2 | 24 / 25 / 25 | 19 / 19 / 20 | -6 ms |
| E | 24 / 24 / 25 | 19 / 19 / 20 | -5 ms |

## POSIX runtime (dash)

| Scenario | baseline | final `next` | change (median) |
| --- | ---: | ---: | ---: |
| `version` | 11 / 11 / 12 | 8 / 8 / 9 | -3 ms |
| A | 17 / 18 / 18 | 13 / 13 / 14 | -5 ms |
| B | 95 / 97 / 101 | 42 / 43 / 43 | -56% |
| C | 24 / 25 / 26 | 19 / 19 / 20 | -6 ms |
| D | 23 / 24 / 25 | 19 / 19 / 20 | -5 ms |
| D2 | 25 / 25 / 25 | 19 / 19 / 20 | -6 ms |
| E | 25 / 25 / 26 | 19 / 19 / 21 | -6 ms |

## Interpretation

- The gain is concentrated in the first load: the two subprocesses started by
  the released version are gone, and B falls by 56% in both runtimes.
- The other scenarios improve by 3-6 ms from the `-S` launcher and the cheaper
  evaluation path; no scenario regressed.
- The chart plots medians with the same scale for both panels, so the Bash and
  POSIX runtimes can be compared directly.

## Reproduce

```bash
tools/benchmark.sh -n 20 -r /usr/bin/direnv
DIRENV_RUNTIME=posix DIRENV_POSIX_SH=/usr/bin/dash \
  tools/benchmark.sh -n 20 -r /usr/bin/direnv

python3 tools/benchmark-chart.py \
  docs/planning/benchmark-baseline-vs-next.json \
  docs/planning/benchmark-baseline-vs-next.svg
```

See `../BASELINE.md` for the full history of earlier measurements.
