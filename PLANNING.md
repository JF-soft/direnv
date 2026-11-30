# Project status and plan

## Current status

Initial implementation is complete and validated on Linux/Omarchy. The clone
passes the upstream bash, stdlib, fish, elvish, zsh, and tcsh suites. The
MSYS2 `msys` port now also passes the required stdlib and bash suites and the
project tests (see BASELINE.md).

## Completed

- [x] Clone upstream direnv into `upstream/` as the reference and sync source.
- [x] Implement `bin/direnv` in Python using only the standard library.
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
- [x] Add shell support for bash, zsh, fish, elvish, json, gzenv, tcsh, a
  basic pwsh implementation, and the xonsh hook (#15).
- [x] Reuse `upstream/stdlib.sh` without modifications.
- [x] Run the upstream bash suite successfully.
- [x] Run the upstream stdlib suite successfully.
- [x] Run the upstream fish suite successfully (fish 4.9.3).
- [x] Run the upstream elvish suite successfully (elvish 0.21.0).
- [x] Run the upstream zsh suite successfully (zsh 5.9.2).
- [x] Run the upstream tcsh suite successfully (tcsh 6.24.16).
- [x] Add project tests in `tests/test_direnv.py` (31 tests, including the
  JSON flow used by the xonsh hook and the no-`.envrc` fast path that must
  not start bash).
- [x] Add `PKGBUILD` and verify that `makepkg` builds the package.
- [x] Add the MSYS2 packaging in `msys2/PKGBUILD` for the `MSYSTEM=MSYS`
  environment (mirrors the AUR layout: `/usr/bin/direnv`,
  `/usr/share/direnv/stdlib.sh`, man pages, tests).
- [x] Port the clone to the MSYS2 `msys` environment: force real Cygwin
  symlinks for the upstream symlink tests (`MSYS=winsymlinks:sys`) and avoid
  the extra `direnv stdlib` process per export (cached substituted stdlib) so
  the upstream `process-fork` timing test passes. Validated on Linux and
  MSYS2.
- [x] Add `LICENSE` and `BASELINE.md`.
- [x] Run the upstream suites against the real direnv v2.38.2 on Linux and
  record the baseline in `BASELINE.md`.
- [x] Run the upstream suite against the real direnv built for Windows (UCRT64
  Go, native exe) and record the MSYS2 reference baseline in `BASELINE.md`.
- [x] Vendor the upstream acceptance suite in `tests/upstream/test` and run it
  from `PKGBUILD` `check()` through `tools/run-upstream-tests.sh`.
- [x] Translate development artifacts (comments, console messages, docs) to
  English.
- [x] Measure the MSYS2 startup floor, `export` scenarios and xonsh `cd`
  latency against the native Go reference, record them in `BASELINE.md`, and
  add `tools/benchmark.sh` to reproduce them. Targets: < 250 ms for the
  common `cd`, < 1 s for a project load.

## Pending

### Acceptance and baseline

- [x] #1 (Linux) Run the upstream suite against the real direnv v2.38.2 and
  record the baseline in `BASELINE.md`.
- [x] #1 (MSYS2) Run the upstream suite against the real direnv binary and
  complete the baseline in `BASELINE.md`. Built from `upstream/` at `v2.38.2`
  with UCRT64 Go as a native Windows exe: the reference fails `stdlib` at
  `dotenv_fifo` and `bash` at `space dir` for platform reasons (a native exe
  cannot interoperate with an MSYS shell), which is exactly the gap this
  repository covers; the clone passes both.
- [x] #2 Run `test/direnv-test.fish` with fish installed (passes, exit 0).
- [x] #3 Run `test/direnv-test.elv` with elvish installed (passes, exit 0).
- [x] #4 Confirm the zsh port (`test/direnv-test.zsh` passes, exit 0).
- [x] #5 Confirm the tcsh port (`test/direnv-test.tcsh` passes, exit 0; the
  escape defect for control characters, UTF-8, and `"` values is tracked
  separately in issue #16).

### Windows / MSYS2

- [x] #6 Validate path handling in the MSYS2 `msys` environment, including paths
  containing `\b` and `\r` (the upstream
  `special-characters/backspace/return` test passes in MSYS2).
- [x] #7 Validate command lookup and `exec` on Windows: `direnv exec` resolves
  commands with and without the `.exe` extension under the msys Python
  (Cygwin stat appends it).
- [x] #8 `os.execve` replaces the process correctly under the msys Python;
  validated with the project `exec` tests and a `cmd //c` run.
- [ ] #9 Complete the PowerShell (`pwsh`) export escaping and hook.
- [x] #10 Validate the package installation under MSYS2 (`makepkg -si`) and
  verify that `stdlib.sh` is found after installation (installed
  direnv-2.38.2-4 from the release asset; `check()` runs the project and
  upstream suites from the tarball, and the installed binary finds
  `/usr/share/direnv/stdlib.sh`, generates the hook and `exec`s with the
  loaded environment). The `noextract`/`prepare` symlink fix missed tag
  `v2.38.2-4` and ships in `v2.38.2-5` together with `python>=3.11`;
  validated by building and installing 2.38.2-5 from the release tarball
  (31 project tests and the stdlib/bash suites pass, and the installed files
  are byte-identical to the working tree).

### Remaining compatibility work

- [ ] #11 Implement the remaining upstream shells: `gha`, `murex`, `vim`,
  `systemd`.
- [x] #12 Add tests for `direnv exec`, `direnv status`, and `direnv prune` beyond
  the upstream coverage.
- [x] #13 Add a real xonsh integration test when xonsh is available.
- [x] #15 Add a first-class xonsh hook: `hook xonsh` generates Python code
  (subprocess `export json`, apply the diff to `XSH.env`, `events.on_chdir`
  plus one run at startup), self-path substitution, `export xonsh` rejects
  with a clear message, docs in man/README/AGENTS, and the integration test
  from #13 validated with the system xonsh (implemented and verified in
  v2.38.2-2).
- [x] #14 Review `direnv edit` behavior against upstream in interactive use
  (editor fallback, allow-after-edit timing, and editor exit status match
  upstream; covered by four tests in `tests/test_direnv.py`).

Issue tracking lives in https://github.com/JF-soft/direnv/issues; this file is
the project plan, and each pending item is mirrored in its issue.

## Known limitations

- `pwsh` support is minimal.
- `gha`, `murex`, `vim`, and `systemd` shells are not implemented.
- The upstream Go unit tests do not apply to this clone.
- The real direnv baselines on Linux and MSYS2 are recorded in `BASELINE.md`;
  under MSYS2 the native Windows reference fails for platform reasons, and
  the clone passes the required suites.
- The upstream zsh and tcsh suites pass. The tcsh escape defect for control
  characters, UTF-8, and `"` values is inherited from upstream and tracked in
  issue #16; it is not covered by `test/direnv-test.tcsh`.

## Verification commands

```bash
# Required upstream suites (stdlib + bash), from the vendored copy
tools/run-upstream-tests.sh

# Every suite whose shell is installed
tools/run-upstream-tests.sh all

# Project tests
python3 -m unittest discover tests
```
