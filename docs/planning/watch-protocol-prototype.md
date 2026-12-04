# Prototype verdict: file-based watch channel

**Branch:** `proto-watch-protocol` (throwaway, not for merge).
**Question:** does removing the `direnv watch` Python subprocess from the
first-load path pay for a change of the watch protocol?

## What changed

`watch_file` in `stdlib_posix.sh` and in a prototype Bash overlay
(`stdlib_overlay.sh`, loaded after the verbatim upstream library) appends each
path to a core-provided temp file instead of calling `direnv watch`. The
runtime applies the collected paths to the core watch registry after
evaluation, merging any watches still produced by commands that use the old
protocol. `watch_dir` kept its original subprocess because it needs recursive
expansion. Project tests (91), the upstream suites and the cross-runtime
contract stayed green with the prototype.

## Measurement note

The first comparison was misleading: the two series were run in separate
sessions under different load, and scenario A (which never touches the watch
protocol) moved from ~100 ms to ~185 ms. Both series were discarded. The
numbers below come from back-to-back runs on the same machine, 20 runs each,
scenario B (authorized first load), median in ms.

| Platform | Runtime | Baseline B | Prototype B | Delta |
| --- | --- | ---: | ---: | ---: |
| MSYS2 msys | bash | 749 | 651 | -98 (-13.1%) |
| WSL2 Arch | bash | 149 | 111 | -38 (-25.5%) |

Component timings on MSYS2 (median, 20 runs) support the mechanism: `direnv
watch bash` is 136 ms, `direnv dump json` 123 ms, the Python floor 89 ms, and
`bash + stdlib.sh` 77 ms. Removing one Python process removes roughly the
observed 98 ms from B.

## Verdict

The assumption was sound: a first load spawns several Python processes, and
`direnv watch` is one of the expensive ones. Back-to-back, the prototype cuts
98 ms on MSYS2 and 38 ms on WSL2 from the first load, which is meaningful and
worth a real implementation decision.

The earlier "do not adopt" conclusion was based on noisy numbers and is
withdrawn. A proper implementation would still need to:

- decide how `watch_dir` avoids its own subprocess (recursive expansion in the
  core, or keep it and accept a smaller gain);
- decide the policy change that lets a Bash overlay sit on top of the verbatim
  upstream `stdlib.sh` (ADR + AGENTS update + tarball/PKGBUILD entries);
- encode the new protocol in the Compatibility contract and its scenarios;
- re-measure with the final design before tagging a release.

Keep this branch as the primary source for that decision.
