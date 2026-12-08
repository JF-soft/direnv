# Project status and plan

## Current status

The clone implements the commands and shells covered by the upstream
acceptance suite and passes the vendored bash, stdlib, fish, elvish, zsh, tcsh,
pwsh and murex suites on Linux (Omarchy during initial development; WSL2 for
the cross-checks from Windows). The MSYS2 `msys` port passes the required
stdlib and bash suites and the project tests (see `docs/BASELINE.md`).

`v2.38.2-15` is the current release on `main`, which adds the runtime-driven
serialization work to the POSIX runtime stdlib wave (#53), the upstream shells
(#11: `gha`, `vim`, `murex`, `systemd`), PowerShell support (#9), the absolute
`/usr/bin/python3` shebang (#7) and the startup work (#21, #22). Watch
registration and the environment dump use files instead of `direnv`
subprocesses, so a first authorized `.envrc` load is ~45 ms on Omarchy with
either runtime (see issue #61 and `docs/BASELINE.md`). The upstream acceptance
suites, the project tests and the cross-runtime contract scenarios pass on
`main`.

Three upstream defects are still open upstream (upstream direnv/direnv#1676
and #1677: the vim `\n` and systemd `\'` escaping, tracked here as #23 and #24;
and the tcsh export escaping, #16). Their fixes are held on the
`escaping-fixes` branch and covered by the project tests, the upstream suites
and the escape-check tools. `main` keeps upstream byte parity until upstream
resolves those bugs; the branch is applied after that. The release steps are
recorded in #60.

## Completed

### Core implementation

- [x] Clone upstream direnv into `upstream/` as the reference and sync source.
- [x] Implement the clone in Python (`lib/direnv/main.py`, launched by
  `bin/direnv`) using only the standard library.
- [x] Implement the direnv state protocol: `DIRENV_DIR`, `DIRENV_FILE`,
  `DIRENV_WATCHES`, `DIRENV_DIFF`, `DIRENV_REQUIRED`.
- [x] Implement the `gzenv` format (JSON + zlib + base64 URL-safe).
- [x] Implement authorization with `allow` / `deny`, aliases, and
  `allowed-required` files.
- [x] Implement `.envrc` / `.env` discovery and loading through the upstream
  `stdlib.sh`.
- [x] Implement the commands needed by the acceptance suite:
  `allow`, `deny`, `export`, `hook`, `stdlib`, `status`, `reload`, `exec`,
  `dotenv`, `watch`, `watch-dir`, `watch-list`, `watch-print`, `current`,
  `dump`, `apply_dump`, `show_dump`, `check-required`, `fetchurl`, `prune`,
  `edit`, `log`, `version`, `help`.
- [x] Reuse `upstream/stdlib.sh` without modifications.
- [x] Translate development artifacts (comments, console messages, docs) to
  English.

### Shells and compatibility

- [x] Add shell support for bash, zsh, fish, elvish, json, gzenv, tcsh, pwsh
  (PowerShell 7.2+, full escaping and hook), gha, vim, and the xonsh hook.
- [x] #14 Review `direnv edit` behavior against upstream in interactive use
  (editor fallback, allow-after-edit timing, and editor exit status match
  upstream; covered by four tests in `tests/test_direnv.py`).
- [x] #15 Add a first-class xonsh hook: `hook xonsh` generates Python code
  (subprocess `export json`, apply the diff to `XSH.env`, `events.on_chdir`
  plus one run at startup), self-path substitution, `export xonsh` rejects
  with a clear message, docs in man/README/AGENTS, and the integration test
  from #13 validated with the system xonsh (implemented and verified in
  v2.38.2-2).
- [x] #9 Complete the PowerShell support: port `internal/cmd/shell_pwsh.go`
  (verbatim-string values, `${env:...}` keys with `\xHH` for `* ? : = [ ]`,
  backtick-escaped braces, `Remove-Item -LiteralPath` unsets, unsets before
  exports) and the hook with its PowerShell 7.2 minimum check. The upstream
  `test/direnv-test.ps1` suite now runs through `tools/run-upstream-tests.sh
  ps1` and passes against pwsh 7.7.0; seven unit tests cover the escaping
  (released as v2.38.2-8).
- [x] Port the `gha` and `vim` export targets from upstream (part of #11):
  gha emits the `$GITHUB_ENV` heredoc format with a fresh random delimiter
  per value, skips keys outside `^[A-Za-z_][A-Za-z0-9_]*$` with the same
  warning, and treats removals as a no-op; vim emits `call setenv(...)` with
  upstream's escaping and its hook message points at the direnv.vim plugin.
  Ten unit tests plus CLI tests cover both, and an end-to-end Neovim
  (0.12.6, UCRT64) round trip checked quotes, UTF-8, the removal with
  `v:null`, and the newline behavior (upstream escapes `\n` inside a
  single-quoted string, which Vim keeps literal; upstream marks it TODO).
  Released as v2.38.2-9.
- [x] #11 Port the remaining upstream shells: `murex` and `systemd` (shipped
  in v2.38.2-10). murex emits a single JSON document matching Go's
  encoding/json (compact, sorted keys, literal UTF-8, HTML-escaped `<>&`) and
  has the upstream `event: onPrompt` hook; systemd emits an EnvironmentFile
  with the upstream sanitizer and skips removals. The upstream
  `test/direnv-test.mx` suite runs through `tools/run-upstream-tests.sh mx`
  and passes with murex 7.4.2002 (WSL2 Arch); the systemd output was applied
  through a real transient service (PID 1) and PLAIN, double-quoted and
  `$HOME` values survive the real parser (upstream's single-quote path does
  not; kept as parity documentation in `docs/BASELINE.md`). Nine unit tests port
  TestExport_ok from upstream `shell_systemd_test.go`.
- [x] Port the vim, systemd and tcsh escaping fixes and hold them on the
  `escaping-fixes` branch (historical review in
  `docs/reviews/escaping-fixes-review.md`). `main` keeps upstream byte parity
  until upstream resolves #1672, #1673 and #1678.

### Runtimes and evaluation

- [x] Add a POSIX runtime that evaluates an Envrc with Dash and a clone-owned
  `stdlib_posix.sh`, joined to the upstream Stdlib by the Compatibility
  contract (`docs/posix-stdlib-contract.md`, ADR-0004). An Envrc that uses an
  excluded helper fails with a clear error; changing the POSIX Stdlib
  invalidates POSIX authorizations.
- [x] Move watch registration and the environment dump to files (ADR-0005):
  the shell appends Watch paths and writes its exported variables at exit, and
  the core parses both encodings in-process. Neither runtime starts
  `direnv watch`, `direnv watch-dir` or `direnv dump` during evaluation.
- [x] Expand `watch_dir` recursively in the core, share the file channel
  between both runtimes, and keep Stdlib caching off `tempfile`/`shutil`.
- [x] Load a clone-owned overlay after the verbatim upstream `stdlib.sh`,
  ship it in the tarball and both packages, and include its text in the Bash
  Runtime identity so a change requires a new `direnv allow` (#61).
- [x] Extend the Compatibility contract and cross-runtime scenarios for
  multi-line values, non-shell identifier keys and recursive directory
  watches; verify the identity changes for both runtimes (#61, #58).
- [x] Move `fetchurl`, `source_url`, `direnv_apply_dump` and `direnv_load` into
  the POSIX Stdlib through the POSIX `apply_dump` target, with contract
  scenarios for child dumps, Watch restoration and `file://` fixtures. Group 1
  helpers remain excluded (`docs/planning/posix-excluded-helpers-phase-2.md`).

### Tests and acceptance

- [x] Run the upstream bash suite successfully.
- [x] Run the upstream stdlib suite successfully.
- [x] #2 Run the upstream fish suite successfully (fish 4.9.3, exit 0).
- [x] #3 Run the upstream elvish suite successfully (elvish 0.21.0, exit 0).
- [x] #4 Run the upstream zsh suite successfully (zsh 5.9.2, exit 0).
- [x] #5 Run the upstream tcsh suite successfully (tcsh 6.24.16, exit 0). The
  escape defect for control characters, UTF-8 and `"` values is #16; its fix
  is held on `escaping-fixes` while `main` keeps upstream parity.
- [x] #12 Add tests for `direnv exec`, `direnv status`, and `direnv prune`
  beyond the upstream coverage.
- [x] #13 Add a real xonsh integration test when xonsh is available.
- [x] Add project tests in `tests/test_direnv.py` (31 tests, including the
  JSON flow used by the xonsh hook and the no-`.envrc` fast path that must
  not start bash).
- [x] Vendor the upstream acceptance suite in `tests/upstream/test` and run it
  from `PKGBUILD` `check()` through `tools/run-upstream-tests.sh`.
- [x] #1 (Linux) Run the upstream suite against the real direnv v2.38.2 and
  record the baseline in `docs/BASELINE.md`.
- [x] #1 (MSYS2) Run the upstream suite against the real direnv binary and
  complete the baseline in `docs/BASELINE.md`. Built from `upstream/` at `v2.38.2`
  with UCRT64 Go as a native Windows exe: the reference fails `stdlib` at
  `dotenv_fifo` and `bash` at `space dir` for platform reasons (a native exe
  cannot interoperate with an MSYS shell), which is exactly the gap this
  repository covers; the clone passes both.

### MSYS2 / Windows

- [x] Port the clone to the MSYS2 `msys` environment: force real Cygwin
  symlinks for the upstream symlink tests (`MSYS=winsymlinks:sys`) and avoid
  the extra `direnv stdlib` process per export (cached substituted stdlib) so
  the upstream `process-fork` timing test passes. Validated on Linux and
  MSYS2.
- [x] #6 Validate path handling in the MSYS2 `msys` environment, including
  paths containing `\b` and `\r` (the upstream
  `special-characters/backspace/return` test passes in MSYS2).
- [x] #7 Validate command lookup and `exec` on Windows: `direnv exec` resolves
  commands with and without the `.exe` extension under the msys Python
  (Cygwin stat appends it).
- [x] #8 `os.execve` replaces the process correctly under the msys Python;
  validated with the project `exec` tests and a `cmd //c` run.
- [x] #10 Validate the package installation under MSYS2 (`makepkg -si`) and
  verify that `stdlib.sh` is found after installation. `v2.38.2-5` fixes the
  `noextract`/`prepare` symlink handling that missed `v2.38.2-4` and declares
  `python>=3.11`; validated by building and installing 2.38.2-5 from the
  release tarball (31 project tests and the stdlib/bash suites pass, and the
  installed files are byte-identical to the working tree).

### Packaging and releases

- [x] Add `PKGBUILD` and verify that `makepkg` builds the package.
- [x] Add the MSYS2 packaging in `msys2/PKGBUILD` for the `MSYSTEM=MSYS`
  environment (mirrors the AUR layout: `/usr/bin/direnv`,
  `/usr/lib/direnv/main.py` since 2.38.2-6,
  `/usr/share/direnv/stdlib.sh`, man pages, tests).
- [x] Add `LICENSE` and `docs/BASELINE.md`.
- [x] Release `v2.38.2-5` from a deterministic source tarball, with the
  checksum in both PKGBUILDs verified by the release workflow.
- [x] Release `v2.38.2-6` with the startup-performance work (#21 lazy
  imports, #22 launcher plus precompiled module); the release workflow built
  the tarball and verified the checksums.
- [x] Fix the interpreter selection for MSYS2 MinGW shells: the launcher and
  module use the absolute `#!/usr/bin/python3` shebang, so a shared `.bashrc`
  hook keeps the msys Python from UCRT64/MINGW64 (native Windows Python
  cannot read the msys mounts nor keep POSIX path arguments). Released as
  `v2.38.2-7` with a regression test that puts a poisoned `python3` first in
  `PATH`.
- [x] Release `v2.38.2-14` with the POSIX stdlib wave (#53): validation and
  PATH removal helpers, with both packages' checksums synchronized.
- [x] Release `v2.38.2-15` with the runtime-driven serialization work, without
  the escaping ports so `main` keeps upstream byte parity. The fixes are held
  on `escaping-fixes` (#16, #23, #24) for after upstream resolves them.
- [x] #59 Measure the protocol on Omarchy back to back against the released
  baseline (20 runs, min/median/max and versions in `docs/BASELINE.md`) and
  record the verdict to proceed; #61 applies the review fixes on the runtime
  work (released in `v2.38.2-15`).

### Performance

- [x] Measure the MSYS2 startup floor, `export` scenarios and xonsh `cd`
  latency against the native Go reference, record them in `docs/BASELINE.md`, and
  add `tools/benchmark.sh` to reproduce them. The same script now also
  measures the startup floor and generated the native Omarchy baseline
  (kernel 7.2.15-4-omarchy, xonsh 0.24.2). Targets: < 250 ms for the common
  `cd`, < 1 s for a project load. The plan was filed as #17-#20 and closed
  with the results.
- [x] #21 Reduce the startup floor with lazy imports and no
  `dataclasses`/`typing`: deferred the expensive modules, replaced the
  dataclasses with plain classes, removed `typing`, and resolved bash on
  first use. On Omarchy the floor fell from 47 to 23 ms, scenario A from 47
  to 24 ms and the first load from 196 to 128 ms; the full suite still
  passes. Recorded in `docs/BASELINE.md`, "Benchmarks".
- [x] #22 Avoid recompiling `bin/direnv` on every start: the implementation
  moved to `lib/direnv/main.py` and `bin/direnv` is a small launcher that
  imports it, so Python reuses the precompiled `.pyc` (`compileall` in both
  PKGBUILDs). The zipapp variant measured 2-4 ms slower at the floor and was
  rejected. On Omarchy the floor fell to 9 ms, scenario A to 9 ms, the first
  load to 75 ms and the other scenarios to ~18 ms; the xonsh `cd` latencies
  fell accordingly. The project tests load `lib/direnv/main.py`; the staged
  install passes the project tests and the required upstream suites.
  Re-measured on MSYS2 in 2.38.2-7: the floor fell from 165 to 45 ms, the
  first load from 760 to 415 ms, and the xonsh `cd` from 780 to 415 ms.
  Recorded in `docs/BASELINE.md`, "Benchmarks".

## Pending

The three ports below are an explicit exception to ADR-0002's "wait for the
upstream merge" rule: they fix real bugs and are covered by the escape-check
tools and the full acceptance suite. They live on the `escaping-fixes` branch,
which is based on `main`; `main` keeps upstream byte parity and the branch is
merged only after the upstream issues are resolved.

- [ ] #23 Vim `\n` escaping. The port is held on `escaping-fixes` (ported
  from `bb28091`) and `tools/vim-escape-check.sh` passes all checks there;
  upstream PR direnv/direnv#1673 is still open and our report #1676 was closed
  as a duplicate in its favor. The fork branch
  `JF-soft/direnv-go:fix-vim-escape` stays as a fallback reference.
- [ ] #24 Systemd `\'` escaping. Held on `escaping-fixes` (ported from
  `2067849`); `TestExport_ok` Ex1/Ex11 and the project tests cover it there.
  Upstream PR direnv/direnv#1678 (report #1677) is still open.
  `tools/systemd-escape-check.sh` runs through a user transient service
  (`systemd-run --user`), so it needs no root or polkit authorization: PART A
  passes on `main`, PART B reproduces the defect there, and both pass on
  `escaping-fixes`.
- [ ] #16 Tcsh export escaping for control characters, UTF-8 and `"`
  values. Held on `escaping-fixes` (ported from `d67800c`); all 15 checks of
  `tools/tcsh-escape-check.sh` pass there and the upstream tcsh suite stays
  green. Upstream PR direnv/direnv#1672 is still open.

### Performance follow-up

#21 (lazy imports) and #22 (precompiled module) are implemented and
measured. On Omarchy the startup floor went from 47 ms (2.38.2-5) to 9 ms
(2.38.2-6), scenario A from 47 to 9 ms, the first load from 196 to 75 ms,
and the other scenarios from ~47 to ~18 ms; the xonsh `cd` latencies fell by
the same proportions. On MSYS2 (2.38.2-7) the floor fell from 165 to 45 ms,
scenario A from 164 to 46 ms, the first load from 760 to 415 ms, the other
scenarios from ~166 to ~74 ms, and the xonsh `cd` from 780 to 415 ms. All
upstream suites and the project tests pass, both from the checkout and from
the installed package. The MSYS2 re-measurement used 20 runs per measurement,
min / median / max, with `tools/benchmark.sh`, and no scenario regressed.
The results, the evolution table and the #22 prototype comparison are in
`docs/BASELINE.md`, "Benchmarks". The file-based protocol on `next` lowers the
Omarchy first load to 45 ms median (`tools/benchmark.sh -n 20`); #60 re-measures
the final design before tagging.

Cython was evaluated on Omarchy before filing the issues: a compiled module
starts in 35 ms, the same as a `.pyc` (35 ms) and below the 47 ms source
script, but it fails the upstream bash suite at `rm`/unload, needs gcc and
Cython at build time, and produces a platform-specific binary. It is
therefore not used; #22 covers the `.pyc`/zipapp path with the standard
library only.

Issues #1-#22 are closed and recorded in Completed, along with the later
runtime work (#53, #59, #61) and the #60 release. #16, #23 and #24 remain open
upstream with their ports held on `escaping-fixes`.
Issue tracking lives in
https://github.com/JF-soft/direnv/issues; this file is the project plan, and
each pending item is mirrored in its issue.

## Known limitations
- Released `main` keeps the tcsh export escape defect inherited from upstream
  (#16); the fix is held on `escaping-fixes` until upstream resolves the bug.
- The startup floor is the Python interpreter start plus the launcher's
  module import (~8–9 ms on Omarchy); the remaining gap to the native Go
  reference is the interpreter itself. The per-run source compilation is
  gone (#22).
- The file dump cannot represent a value containing NUL, and `export -p`
  cannot name keys that are not shell identifiers; those keys are preserved
  from the initial environment instead. `watch_dir` expansion follows
  symlinks through `get_latest_stat`, matching the rest of the Watch registry.
- The upstream Go unit tests do not apply to this clone.
- The real direnv baselines on Linux and MSYS2 are recorded in `docs/BASELINE.md`;
  under MSYS2 the native Windows reference fails for platform reasons, and
  the clone passes the required suites.

## Verification commands

```bash
# Required upstream suites (stdlib + bash), from the vendored copy
tools/run-upstream-tests.sh

# Every suite whose shell is installed
tools/run-upstream-tests.sh all

# Project tests
python3 -m unittest discover tests

# Reproducible benchmarks (startup, export scenarios, xonsh cd latency)
tools/benchmark.sh --reference /path/to/native/direnv.exe --xonsh
```
