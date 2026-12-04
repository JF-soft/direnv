# Prototype verdict: builtin-driven watch and environment dump

**Branch:** `proto-watch-protocol` (throwaway, not for merge).
**Question:** can the two Python subprocesses of a first load — `direnv watch`
and `direnv dump json` — be removed by letting the evaluating shell write to
files that the core reads directly?

## What changed

- `watch_file` writes each path to a core-provided file instead of calling
  `direnv watch`. The core applies the paths to its watch registry after the
  evaluation. `watch_dir` still uses its original subprocess because it needs
  recursive expansion.
- The `__main__` exit trap writes the exported environment instead of calling
  `direnv dump json`: Dash uses the `export -p` builtin, Bash uses
  `compgen -e` plus `printf` to emit NUL-delimited `KEY=VALUE` pairs. The core
  parses both formats in-process.
- Prototype channels are excluded from the exported diff. Non-shell variable
  names such as `ProgramFiles(x86)`, which `export -p` cannot represent, are
  preserved from the initial environment.

Project tests (91), the upstream suites and the cross-runtime contract stayed
green with the prototype.

## Measurement note

Comparisons are back-to-back, 20 runs, scenario B (authorized first load),
median in ms. An earlier pair across different sessions was discarded because
scenario A doubled under external load.

| Platform | Baseline | Watch removed | Watch + dump removed |
| --- | ---: | ---: | ---: |
| MSYS2 msys | 775 | 651 | **553 (-28.6%)** |
| WSL2 Arch | 160 | 111 | **95 (-40.6%)** |
| Omarchy (native Linux) | 102 (bash) / 97 (posix) | not measured | **49 (-52%) / 46 (-53%)** |

For Omarchy the two values are the Bash and POSIX runtimes; the intermediate
"watch removed" stage was not measured there. The row comes from issue #59
(2026-12-04): `tools/benchmark.sh -n 20`, back to back against the installed
`direnv` 2.38.2-14 (`main` at `3fb78c7`). Min, median and max for every scenario
and both runtimes are recorded in `../BASELINE.md`. No scenario regressed, so
the change proceeds to implementation; the final design must be measured again
before a release.

Component timings on MSYS2 explain the mechanism: `direnv watch bash` is 136
ms, `direnv dump json` 123 ms, the Python floor 89 ms and `bash + stdlib.sh` 77
ms. The first load now starts only two processes: the `direnv export` Python
process and the evaluating shell.

A final startup pass changed the launcher shebang to `/usr/bin/python3 -S` and
replaced `mkstemp` with fixed paths in direnv's cache directory, removing the
`tempfile` (and transitive `shutil`) imports from evaluation. Back-to-back
against the previous prototype it saves another ~10 ms on MSYS2 (553 to 543
ms) and ~5 ms on WSL2 (78 to 73 ms). Project tests, upstream suites and the
direct-shebang test stayed green with `-S`.

Two implementation traps were found and fixed during the prototype: the core
was reading the dump file before waiting for the exit trap, and `export -p`
cannot represent environment keys that are not valid shell identifiers.

## Verdict

The gain is substantial on both platforms and worth a real implementation
decision. The earlier "do not adopt" conclusion was based on noisy numbers and
is withdrawn.

A proper implementation still needs to:

- decide how `watch_dir` avoids its own subprocess (recursive expansion in the
  core) or accept a smaller gain;
- decide the policy change that lets the Bash overlay sit on top of the
  verbatim upstream `stdlib.sh` (ADR, AGENTS update, tarball and PKGBUILD
  entries);
- formalize both file protocols in the Compatibility contract and scenarios;
- re-measure the final design before tagging a release.

Keep this branch as the primary source for that decision. Issue #59 confirms
the gain on native Omarchy: the first load falls from 102 to 49 ms with Bash
and from 97 to 46 ms with POSIX, with no regressions in any scenario. The
prototype is not a release candidate: re-measure the final design (#57, #58)
before tagging (#60).
