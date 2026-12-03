# Benchmark comparison: `main` vs `next`

**Date:** 2026-12-03
**Branches:** `main` at `3a879fd`, `next` at `26c94e6`
**Method:** `tools/benchmark.sh`, 20 runs per measurement, min / median / max
in milliseconds, no runs discarded. Each platform pair was measured back to
back with the same checkout layout, Python and environment. These numbers are
not comparable with older `BASELINE.md` tables taken under different load.

![Median latency, main vs next](benchmark-main-vs-next.svg)

## Scenarios

| Scenario | Meaning |
| --- | --- |
| `version` | `direnv version` through the launcher shebang (startup floor) |
| A | no `.envrc`, no state |
| B | authorized `.envrc`, first load |
| C | unauthorized `.envrc` |
| D | unchanged `.envrc`, state loaded |
| D2 | inherited `.envrc` from a subdirectory |
| E | unload |

## MSYS2 `msys`

Values are `min / median / max` in ms. Delta is `next - main` on the median.

| Scenario | main | next | Delta |
| --- | ---: | ---: | ---: |
| `version` | 79 / 85 / 90 | 57 / 60 / 64 | -25 |
| A | 81 / 85 / 99 | 62 / 65 / 71 | -20 |
| B | 424 / 444 / 845 | 487 / 503 / 549 | +59 |
| C | 78 / 81 / 88 | 95 / 101 / 109 | +20 |
| D | 76 / 79 / 84 | 97 / 102 / 108 | +23 |
| D2 | 80 / 84 / 95 | 90 / 99 / 113 | +15 |
| E | 78 / 83 / 96 | 90 / 95 / 107 | +12 |

## WSL2 Arch Linux (native filesystem)

| Scenario | main | next | Delta |
| --- | ---: | ---: | ---: |
| `version` | 12 / 13 / 15 | 13 / 14 / 16 | +1 |
| A | 12 / 13 / 16 | 13 / 14 / 17 | +1 |
| B | 92 / 97 / 145 | 97 / 103 / 111 | +6 |
| C | 23 / 25 / 27 | 23 / 26 / 29 | +1 |
| D | 22 / 25 / 27 | 23 / 25 / 30 | 0 |
| D2 | 22 / 25 / 28 | 22 / 25 / 28 | 0 |
| E | 24 / 25 / 29 | 23 / 25 / 30 | 0 |

## Startup floor detail

| Component | MSYS main | MSYS next | WSL2 main | WSL2 next |
| --- | ---: | ---: | ---: | ---: |
| `bash -c :` | 43 / 45 / 58 | 26 / 27 / 30 | 2 / 2 / 4 | 2 / 2 / 4 |
| `python3 -c pass` | 67 / 76 / 92 | 41 / 44 / 66 | 10 / 11 / 14 | 10 / 11 / 67 |
| old eager-import set | 131 / 138 / 255 | 125 / 135 / 142 | 40 / 43 / 46 | 40 / 41 / 45 |
| source compilation | 86 / 139 / 158 | 48 / 50 / 55 | 32 / 34 / 36 | 14 / 15 / 17 |
| `python3 <clone> version` | 76 / 83 / 90 | 56 / 60 / 62 | 12 / 13 / 15 | 12 / 13 / 15 |

## Interpretation

- On MSYS2, `next` is about 20-25 ms faster for startup and the no-`.envrc`
  fast path. Lazy imports in the entry point, the shell registry and the
  command dispatcher remove work that `main` does on every invocation.
- On MSYS2, the paths that load state are 12-23 ms slower and a first load is
  about 59 ms slower: the split modules and the runtime seam are imported on
  demand, and the Bash evaluation then dominates. All values remain inside
  the frozen targets (< 250 ms for A/D/D2/E, < 1 s for B).
- On WSL2 with a native filesystem, all differences are within noise
  (0-6 ms). The architecture change is neutral there.
- The chart plots medians; the tables keep min and max so long-tail outliers
  remain visible.

## Reproduce

```bash
# main checkout in a temporary directory, then next from the working tree
tools/benchmark.sh
```

The temporary checkouts used for this comparison were removed after the
measurements. See `BASELINE.md` for the per-phase history and the frozen
targets.
