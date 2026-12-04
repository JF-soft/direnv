# Prototype verdict: file-based watch channel

**Branch:** `proto-watch-protocol` (throwaway, not for merge).
**Question:** does removing the `direnv watch` Python subprocess from the
first-load path pay for a change of the watch protocol?

## What changed

`watch_file` in `stdlib_posix.sh` and in a prototype Bash overlay
(`stdlib_overlay.sh`, loaded after the verbatim upstream library) appends each
path to a core-provided temp file instead of calling `direnv watch`. The
runtime applies the collected paths to the core watch registry after
evaluation. `watch_dir` kept its original subprocess because it needs
recursive expansion. Cross-runtime contract tests, project tests (91) and the
upstream suites stayed green.

## Measurements

`tools/benchmark.sh -n 20`, scenario B (authorized first load), medians in ms.
The baseline is the released `v2.38.2-14` run; the prototype numbers are clean
reruns (an earlier pair was discarded because scenario A doubled under external
load).

| Platform | Runtime | Baseline B | Prototype B | Delta |
| --- | --- | ---: | ---: | ---: |
| MSYS2 msys | bash | 670 | 626 | -44 (-6.6%) |
| MSYS2 msys | posix | 547 | 493 | -54 (-9.9%) |
| WSL2 Arch | bash | 131 | 111 | -20 (-15.3%) |
| WSL2 Arch | posix | 115 | 111 | -4 (-3.5%) |

## Verdict

The saving is real but modest and inconsistent: roughly 20-50 ms where it
matters, and almost nothing for POSIX on Linux. It does not justify changing
the watch protocol, adding a temp file to every evaluation, keeping a special
merge for `watch_dir`, and introducing a Bash overlay that would require
changing the "verbatim `stdlib.sh`" policy. Decision: **do not adopt**. Keep
the prototype branch only as evidence.

If performance becomes a goal, measure the next candidate against the same
clean protocol first; process creation in MSYS2 remains the dominant cost and
the Python/import floor is unavoidable in the current architecture.
