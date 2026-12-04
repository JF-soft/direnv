# Benchmark comparison: `main` vs `next`

**Date:** 2026-12-03
**Branches:** `main` at `3a879fd`; `next` at `26c94e6` for MSYS2/WSL2 and at
`af6354e` for Omarchy
**Method:** `tools/benchmark.sh`, 20 runs per measurement, min / median / max
in milliseconds, no runs discarded. Each platform pair was measured back to
back with the same checkout layout, Python and environment. These numbers are
not comparable with older `../BASELINE.md` tables taken under different load.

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

## Omarchy (native Linux)

`main` at `3a879fd` vs `next` at `af6354e` (clean working tree), measured back
to back with the same method. Linux 7.2.15-4-omarchy, bash 5.3.20, Python
3.14.8.

| Scenario | main | next | Delta |
| --- | ---: | ---: | ---: |
| `version` | 9 / 9 / 9 | 8 / 9 / 9 | 0 |
| A | 9 / 9 / 10 | 9 / 10 / 10 | +1 |
| B | 73 / 74 / 77 | 76 / 77 / 78 | +3 |
| C | 17 / 18 / 18 | 18 / 19 / 19 | +1 |
| D | 17 / 18 / 18 | 18 / 18 / 19 | 0 |
| D2 | 17 / 18 / 19 | 18 / 18 / 19 | 0 |
| E | 17 / 18 / 18 | 18 / 18 / 19 | 0 |

## Startup floor detail

| Component | MSYS main | MSYS next | WSL2 main | WSL2 next | Omarchy main | Omarchy next |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `bash -c :` | 43 / 45 / 58 | 26 / 27 / 30 | 2 / 2 / 4 | 2 / 2 / 4 | 0 / 0 / 0 | 0 / 0 / 0 |
| `python3 -c pass` | 67 / 76 / 92 | 41 / 44 / 66 | 10 / 11 / 14 | 10 / 11 / 67 | 7 / 8 / 8 | 7 / 8 / 8 |
| old eager-import set | 131 / 138 / 255 | 125 / 135 / 142 | 40 / 43 / 46 | 40 / 41 / 45 | 32 / 32 / 33 | 31 / 32 / 34 |
| source compilation | 86 / 139 / 158 | 48 / 50 / 55 | 32 / 34 / 36 | 14 / 15 / 17 | 9 / 9 / 9 | 10 / 10 / 11 |
| `python3 <clone> version` | 76 / 83 / 90 | 56 / 60 / 62 | 12 / 13 / 15 | 12 / 13 / 15 | 9 / 9 / 10 | 9 / 9 / 9 |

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
- On Omarchy the two branches are also at parity: median deltas are 0-3 ms,
  the floor is ~9 ms and a first load ~74-77 ms for both. The chart keeps a
  separate scale per panel, so the Omarchy bars are much shorter than the
  MSYS2 ones.
- The chart plots medians; the tables keep min and max so long-tail outliers
  remain visible.

## Reproduce

```bash
# next from the working tree; main from a clean checkout of the commit
tools/benchmark.sh -n 20
DIRENV_BIN=/path/to/main/bin/direnv tools/benchmark.sh -n 20
```

The temporary checkouts used for this comparison were removed after the
measurements. For a comparison with the native Go reference on Omarchy, see
`benchmark-upstream-vs-next.md`. See `../BASELINE.md` for the per-phase history
and the frozen targets.
