# Project status and plan

## Current status

Initial implementation is complete and validated on Linux/Omarchy. The clone is
usable as a `direnv` replacement for the upstream bash and stdlib test suites.

## Completed

- [x] Clone upstream direnv into `upstream/` for reference and acceptance tests.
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
- [x] Run `upstream/test/direnv-test.bash` successfully.
- [x] Run `upstream/test/stdlib.bash` successfully.
- [x] Run `upstream/test/direnv-test.fish` successfully (fish 4.9.3).
- [x] Run `upstream/test/direnv-test.elv` successfully (elvish 0.21.0).
- [x] Add project tests in `tests/test_direnv.py` (13 tests, including the
  JSON flow used by the xonsh hook).
- [x] Add `PKGBUILD` and verify that `makepkg` builds the package.
- [x] Add `LICENSE` and `BASELINE.md`.
- [x] Translate development artifacts (comments, console messages, docs) to
  English.

## Pending

### Acceptance and baseline

- [ ] #1 Run the upstream suite against the real direnv binary on MSYS2 and record
  the baseline in `BASELINE.md`.
- [x] #2 Run `upstream/test/direnv-test.fish` with fish installed (passes, exit 0).
- [x] #3 Run `upstream/test/direnv-test.elv` with elvish installed (passes, exit 0).
- [x] #2, #3 Confirm the fish and elvish ports against their upstream test suites.
- [x] #4 Confirm the zsh port (manual validation; upstream has no zsh tests).
- [x] #5 Confirm the tcsh port (manual validation; the upstream tcsh test is
  broken and commented out upstream).

### Windows / MSYS2

- [ ] #6 Validate path handling in the MSYS2 `msys` environment, including paths
  containing `\b` and `\r`.
- [ ] #7 Validate command lookup and `exec` on Windows (`PATHEXT`, `.exe`).
- [ ] #8 Replace or adapt `os.execve` for Windows if needed.
- [ ] #9 Complete the PowerShell (`pwsh`) export escaping and hook.
- [ ] #10 Validate the package installation under MSYS2 (`makepkg -si`) and
  verify that `stdlib.sh` is found after installation.

### Remaining compatibility work

- [ ] #11 Implement the remaining upstream shells: `gha`, `murex`, `vim`,
  `systemd`.
- [ ] #12 Add tests for `direnv exec`, `direnv status`, and `direnv prune` beyond
  the upstream coverage.
- [x] #13 Add a real xonsh integration test when xonsh is available.
- [x] #15 Add a first-class xonsh hook: `hook xonsh` generates Python code
  (subprocess `export json`, apply the diff to `XSH.env`, `events.on_chdir`
  plus one run at startup), self-path substitution, `export xonsh` rejects
  with a clear message, docs in man/README/AGENTS, and the integration test
  from #13 validated with the system xonsh (implemented and verified in
  v2.38.2-2).
- [ ] #14 Review `direnv edit` behavior against upstream in interactive use.

Issue tracking lives in https://github.com/JF-soft/direnv/issues; this file is
the project plan, and each pending item is mirrored in its issue.

## Known limitations

- `pwsh` support is minimal.
- `gha`, `murex`, `vim`, and `systemd` shells are not implemented.
- The upstream Go unit tests do not apply to this clone.
- The real direnv baseline has not been run because Go is not installed in the
  current environment.
- zsh and tcsh validation is manual (upstream has no zsh tests; the upstream
  tcsh test is broken). Both hooks and exports were validated in real shell
  sessions.

## Verification commands

```bash
chmod +x bin/direnv
PATH="$PWD/bin:$PATH" bash upstream/test/direnv-test.bash
PATH="$PWD/bin:$PATH" bash upstream/test/stdlib.bash
python3 -m unittest discover tests
```
