# Project status and plan

## Current status

The clone implements the commands and shells covered by the upstream
acceptance suite and passes the vendored bash, stdlib, fish, elvish, zsh, and
tcsh suites on Linux (Omarchy during initial development; WSL2 for the
cross-checks from Windows). The MSYS2 `msys` port passes the required stdlib
and bash suites and the project tests (see `BASELINE.md`).

`v2.38.2-10` is the current release. It completes the upstream shells (#11:
`gha`, `vim`, `murex`, `systemd`) on top of the 2.38.2-8 PowerShell support
(#9), the 2.38.2-7 interpreter fix (the absolute `/usr/bin/python3` shebang,
so a shared `.bashrc` hook keeps using the msys Python from UCRT64/MINGW64
shells), and the 2.38.2-6 startup work (#21 lazy imports, #22 launcher plus
precompiled module). On Omarchy the startup floor is 9 ms (down from 47 ms
in -5); on MSYS2 the floor fell from 165 to 45 ms and the first load from
760 to 415 ms (see `BASELINE.md`). The upstream acceptance suites pass in
full on Linux: bash, stdlib, fish, elvish, zsh, tcsh, pwsh and murex. Two
further upstream defects are under report (upstream direnv/direnv#1676 and
#1677: the vim `\n` escaping and the systemd `\'` escaping, tracked here as
#23 and #24), and the tcsh export escaping inherited from upstream is #16.

## Completed

### Core implementation

- [x] Clone upstream direnv into `upstream/` as the reference and sync source.
- [x] Implement the clone in Python (`lib/direnv_mod.py`, launched by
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
  not; kept as parity documentation in `BASELINE.md`). Nine unit tests port
  TestExport_ok from upstream `shell_systemd_test.go`.

### Tests and acceptance

- [x] Run the upstream bash suite successfully.
- [x] Run the upstream stdlib suite successfully.
- [x] #2 Run the upstream fish suite successfully (fish 4.9.3, exit 0).
- [x] #3 Run the upstream elvish suite successfully (elvish 0.21.0, exit 0).
- [x] #4 Run the upstream zsh suite successfully (zsh 5.9.2, exit 0).
- [x] #5 Run the upstream tcsh suite successfully (tcsh 6.24.16, exit 0; the
  escape defect for control characters, UTF-8, and `"` values is tracked
  separately in #16).
- [x] #12 Add tests for `direnv exec`, `direnv status`, and `direnv prune`
  beyond the upstream coverage.
- [x] #13 Add a real xonsh integration test when xonsh is available.
- [x] Add project tests in `tests/test_direnv.py` (31 tests, including the
  JSON flow used by the xonsh hook and the no-`.envrc` fast path that must
  not start bash).
- [x] Vendor the upstream acceptance suite in `tests/upstream/test` and run it
  from `PKGBUILD` `check()` through `tools/run-upstream-tests.sh`.
- [x] #1 (Linux) Run the upstream suite against the real direnv v2.38.2 and
  record the baseline in `BASELINE.md`.
- [x] #1 (MSYS2) Run the upstream suite against the real direnv binary and
  complete the baseline in `BASELINE.md`. Built from `upstream/` at `v2.38.2`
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
  `/usr/lib/direnv/direnv_mod.py` since 2.38.2-6,
  `/usr/share/direnv/stdlib.sh`, man pages, tests).
- [x] Add `LICENSE` and `BASELINE.md`.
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

### Performance

- [x] Measure the MSYS2 startup floor, `export` scenarios and xonsh `cd`
  latency against the native Go reference, record them in `BASELINE.md`, and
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
  passes. Recorded in `BASELINE.md`, "Benchmarks".
- [x] #22 Avoid recompiling `bin/direnv` on every start: the implementation
  moved to `lib/direnv_mod.py` and `bin/direnv` is a small launcher that
  imports it, so Python reuses the precompiled `.pyc` (`compileall` in both
  PKGBUILDs). The zipapp variant measured 2-4 ms slower at the floor and was
  rejected. On Omarchy the floor fell to 9 ms, scenario A to 9 ms, the first
  load to 75 ms and the other scenarios to ~18 ms; the xonsh `cd` latencies
  fell accordingly. The project tests load `lib/direnv_mod.py`; the staged
  install passes the project tests and the required upstream suites.
  Re-measured on MSYS2 in 2.38.2-7: the floor fell from 165 to 45 ms, the
  first load from 760 to 415 ms, and the xonsh `cd` from 780 to 415 ms.
  Recorded in `BASELINE.md`, "Benchmarks".

## Pending

- [ ] #23 Port the upstream fix for the vim `\n` escaping once it merges: a
  duplicate of the defect is already fixed by upstream PR
  direnv/direnv#1673 (verified with `tools/vim-escape-check.sh`: all checks
  pass on that branch with vim 9.2 and nvim 0.12.6; our upstream issue
  direnv/direnv#1676 was closed as a duplicate in its favor). The fork
  branch `JF-soft/direnv-go:fix-vim-escape` stays as a fallback reference;
  the port here waits for #1673.
- [ ] #24 Port the upstream fix for the systemd `\'` escaping once it
  merges: our report direnv/direnv#1677 has the fix PR direnv/direnv#1678
  open (from the fork branch `fix-systemd-escape`; `TestExport_ok`
  Ex1/Ex11 updated); `tools/systemd-escape-check.sh` documents the defect
  and B3 fails with byte parity until then. The port is validated on the
  `fix-vim-systemd-escape` branch (clone), on the fork branches, and on the
  fork's combined `fix-escapes` branch.
- [ ] #16 Fix the tcsh export escaping for control characters, UTF-8, and `"`
  values (inherited from upstream; not covered by `test/direnv-test.tcsh`).
  The upstream PR direnv/direnv#1672 is open; the port is validated on the
  `fix-vim-systemd-escape` branch (clone), on the fork branch
  `JF-soft/direnv-go:fix-tcsh-escape` (all 15 checks of
  `tools/tcsh-escape-check.sh` pass), and on the fork's combined
  `fix-escapes` branch; the upstream tcsh suite stays green everywhere.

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
`BASELINE.md`, "Benchmarks".

Cython was evaluated on Omarchy before filing the issues: a compiled module
starts in 35 ms, the same as a `.pyc` (35 ms) and below the 47 ms source
script, but it fails the upstream bash suite at `rm`/unload, needs gcc and
Cython at build time, and produces a platform-specific binary. It is
therefore not used; #22 covers the `.pyc`/zipapp path with the standard
library only.

Issues #1-#22 are closed and recorded in Completed; #16 remains open.
Issue tracking lives in
https://github.com/JF-soft/direnv/issues; this file is the project plan, and
each pending item is mirrored in its issue.

## Known limitations
- The tcsh export escape defect is inherited from upstream and tracked in
  #16.
- The startup floor is the Python interpreter start plus the launcher's
  module import (~9 ms on Omarchy); the remaining gap to the native Go
  reference is the interpreter itself. The per-run source compilation is
  gone (#22).
- The upstream Go unit tests do not apply to this clone.
- The real direnv baselines on Linux and MSYS2 are recorded in `BASELINE.md`;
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
