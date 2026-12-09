# BASELINE — upstream acceptance suite

## Environment

- Omarchy / Arch Linux, kernel 7.2.15-4-omarchy
- Python 3.14.8 (`/usr/bin/python3`)
- GNU bash 5.3.20
- Go 1.27.4 (installed with mise); used only to build the reference direnv
- Ruby 3.4.10 and uv 0.13.10 installed (so `ruby-layout` and `uv-layout` run)
- fish 4.9.3, elvish 0.21.0, zsh 5.9.2, and tcsh 6.24.16 installed
- PowerShell 7.7.0 (portable build) in a WSL2 Ubuntu 24.04 cross-check, so
  `test/direnv-test.ps1` runs
- murex 7.4.2002 in a WSL2 Arch cross-check, so `test/direnv-test.mx` runs;
  that machine runs systemd as PID 1, which is where the `systemd` export
  was applied through a transient service
- xonsh 0.24.2 installed (so the real hook integration test runs)
- Reference: direnv v2.38.2 (tag `v2.38.2`, commit
  `28a73d1df3f387e16f3c7fa888c2a049e0059e7a`), built with
  `CGO_ENABLED=0 go build`
- The read-only `upstream/` clone is checked out at `v2.38.2`.

The original target environment in `AGENTS.md` is the MSYS2 `msys`
environment. Development and validation run on Linux and on MSYS2/Windows; the
baseline for each environment is recorded below.

## How to reproduce

The acceptance suite is vendored verbatim in `tests/upstream/test` (see
`tests/upstream/README.md`). `tools/run-upstream-tests.sh` stages a copy that
reproduces the upstream repository layout and runs the suites:

```bash
# Clone under test
tools/run-upstream-tests.sh all

# Real direnv reference
(cd upstream && CGO_ENABLED=0 go build -o /tmp/direnv-real .)
DIRENV_BIN=/tmp/direnv-real tools/run-upstream-tests.sh all
```

`all` runs every suite whose shell is installed; missing shells are skipped.

## Results

| Suite | real direnv v2.38.2 | clone |
| --- | --- | --- |
| `test/direnv-test.bash` | passes, exit 0 | passes, exit 0 |
| `test/stdlib.bash` (includes `strict_env_test.bash`) | passes, exit 0; `OK (5 tests)` and `OK` | same |
| `test/direnv-test.fish` | passes, exit 0 (fish 4.9.3) | same |
| `test/direnv-test.elv` | passes, exit 0 (elvish 0.21.0) | same |
| `test/direnv-test.zsh` | passes, exit 0 (zsh 5.9.2) | same |
| `test/direnv-test.tcsh` | passes, exit 0 (tcsh 6.24.16) | same |
| `test/direnv-test.ps1` | not measured on this machine | passes, exit 0 (pwsh 7.7.0, WSL2 Ubuntu 24.04) |
| `test/direnv-test.mx` | not measured on this machine | passes, exit 0 (murex 7.4.2002, WSL2 Arch) |
| project tests (`python -m unittest discover tests`) | — | 68 tests pass; the real xonsh hook integration runs when a working xonsh is on PATH |

### tcsh escape check

`tools/tcsh-escape-check.sh` is a separate, byte-level check, not part of the
upstream suite. With tcsh 6.24.16:

- real direnv v2.38.2: PART B fails. A value containing `"` makes the whole
  export unparseable, and control and UTF-8 bytes arrive corrupted.
- the local `direnv-go` reference clone at `fix-tcsh-escape` (upstream PR
  direnv/direnv#1672): all checks pass.
- this clone: PART B fails until the upstream fix is ported, keeping byte
  parity with upstream.

The upstream `test/direnv-test.tcsh` suite exists and passes; it does not cover
those values. See issue #16 for the defect.

### gha, vim, murex and systemd

There is no upstream shell suite for gha, vim or systemd (only Go unit
tests); murex has `test/direnv-test.mx`. The project tests cover the output
format: gha writes the `$GITHUB_ENV` heredoc blocks with a fresh random
delimiter per value and skips invalid keys, vim emits `call setenv(...)`,
murex emits one JSON document like Go's encoding/json, systemd emits an
EnvironmentFile with the upstream sanitizer. An end-to-end check applies
`direnv export vim` inside Neovim 0.12.6 (UCRT64): quotes, UTF-8 and the
`v:null` removal round-trip; a `\n` sequence stays literal, which is
upstream's behavior (marked TODO in `shell_vim.go`).

For systemd, the output was applied through a real transient service
(systemd as PID 1, WSL2 Arch): `PLAIN`, the double-quoted path and a `$HOME`
value survive the real parser, and removals are skipped. Upstream's
single-quote path does not: systemd's EnvironmentFile parser does not treat
`\'` inside single quotes as an escape, so those values arrive corrupted.
The clone keeps upstream's bytes as parity documentation.

### vim and systemd escape checks

`tools/vim-escape-check.sh` and `tools/systemd-escape-check.sh` are
byte-level reproductions of the two upstream defects (issues #23 and #24
here; upstream direnv/direnv#1676 and #1677), in the style of the tcsh
escape check. Each documents the target's quoting semantics (PART A) and
round-trips a `direnv export` through a real editor and a real
transient systemd service (PART B), on WSL2 Arch and on MSYS2. The vim
check runs with nvim 0.12.6 or vim 9.2 — identical PART A semantics and
outcome on both editors, on UCRT64, Arch WSL and MSYS2:

- real upstream v2.38.2 (Linux build from unmodified sources): PART A
  passes; vim B1 fails (a LF arrives as the literal sequence `\n` because
  Vim script single-quoted strings do not interpret escapes) and systemd B3
  fails (the `\'` escape inside single quotes is not honored by the
  EnvironmentFile parser, and `'it''s'` doubling is not either).
- this clone: the same single check fails, byte-identically, keeping parity
  until the upstream fixes are ported.

## MSYS2 (msys environment)

### Environment

- Windows 11 build 26300, MSYS2 `msys2-runtime` 3.6.12, `MSYSTEM=MSYS`
- msys Python 3.14.10 (`/usr/bin/python3`)
- GNU bash 5.3.20 (msys)
- xonsh 0.25.0 (msys), so the real hook integration test runs
- Reference: direnv v2.38.2 built as a native Windows exe with UCRT64 Go
  1.27.4 (`CGO_ENABLED=0 go build`), from the read-only `upstream/` clone
  checked out at `v2.38.2`.

### Results

| Suite | real direnv v2.38.2 (Windows exe) | clone (msys) |
| --- | --- | --- |
| `test/stdlib.bash` | FAILS at `dotenv_fifo`: the native exe cannot open the FIFO MSYS2 emulates (`The system cannot find the file specified`) | passes, exit 0 |
| `test/direnv-test.bash` | FAILS at `space dir`: the exe sees the MSYS2 PATH converted to Windows form, and its export rewrites PATH in that form, so the following `rm` is not found (exit 127) | passes, exit 0 |
| project tests (`python -m unittest discover tests`) | — | 31 tests pass |
| fish, elvish, zsh, tcsh suites | not run (shells not installed; optional under MSYS2) | not run (shells not installed) |

The reference failures are expected and are the reason this repository
exists: upstream direnv is a native Windows binary, and a native binary
cannot interoperate with an MSYS shell (PATH conversion, POSIX FIFOs). The
clone is a Cygwin program (msys Python), so it behaves like a native msys
tool and passes the same suite the real direnv passes on Linux.

### Platform notes

- Symlinks: MSYS2 copies the symlink target by default instead of creating a
  symlink, which breaks the upstream `symlink-changed` test (a copy keeps the
  target's mtime) and the symlink fixtures of the project tests.
  `tools/run-upstream-tests.sh` and `tests/test_direnv.py` export
  `MSYS=winsymlinks:sys` on cygwin to request real Cygwin symlinks; the
  variable is ignored on Linux.
- Interpreter: the launcher uses the absolute shebang `#!/usr/bin/python3`.
  With `#!/usr/bin/env python3`, a shared `.bashrc` hook evaluated from
  UCRT64/MINGW64 selected the native MinGW Python, which does not understand
  the msys mounts (`/usr` became `C:/usr`) and converts POSIX path arguments
  to Windows form; `allow` worked but `export` failed with `could not find
  stdlib.sh`. The absolute interpreter keeps the clone a Cygwin program in
  every MSYS2 shell (fixed in 2.38.2-7).
- Performance: MSYS2 process creation is slow, and the upstream process-fork
  test allows one second. `direnv export` originally started a second Python
  process (`direnv stdlib`) per export; `RC.env` now sources a cached copy of
  the stdlib (kept in direnv's cache directory, with the same self-path
  substitution as `cmd_stdlib`, rewritten atomically only when the stdlib or
  the self path changes; falls back to a temporary file when the cache is
  not usable), and `urllib.request` is imported only by `direnv fetchurl`.
  The first load/reload went from ~1.3 s to ~0.76 s under MSYS2; the
  no-`.envrc`, unchanged and unload cases are ~0.16 s (see Benchmarks).
  Linux is unaffected (slightly faster). Validated: the full bash suite passes
  on Linux with the same change.
- `direnv exec` resolves commands both with and without the `.exe` extension
  (Cygwin stat appends it) and `os.execve` replaces the process under the
  msys Python; validated with `cmd //c` and `cmd.exe //c`.
- File modes: the msys mounts use `noacl` (`mount` reports
  `ntfs (binary,noacl,auto)`), so POSIX permission bits are not representable.
  With msys Python 3.15.2 (2026-12-09), `open(..., 0o600)` and
  `os.chmod(..., 0o600)` both leave a writable file at `0o644` (`0o444` when
  the read-only attribute is set), regardless of the umask. The stdlib cache
  fallback still creates its temporary file with `O_EXCL | O_NOFOLLOW` and a
  random suffix; `tests/test_stdlib_cache.py` checks the exact `0o600` mode
  only where the platform can express it, and asserts the portable property
  (no group or world write bits) everywhere.

## Benchmarks

For the metrics published with each release (Go reference version,
Python/bash/dash toolchain and the comparison tables), see
`docs/RELEASE-METRICS.md`. This file keeps the full investigation history.

### Method

20 runs per measurement, timing with `$EPOCHREALTIME` and reporting min /
median / max in milliseconds (the median is the lower middle value of an even
run series). No run was discarded; the maxima include occasional
background-load outliers. Each series uses the same checkout and Python, and
the stdlib cache was warm; the first load after clearing `XDG_CACHE_HOME` was
not measured separately. The Omarchy clone is the 2.38.2 working tree that
became the 2.38.2-6 release; its numbers were measured after the lazy-import
change (#21) and the precompiled-module change (#22). The MSYS2 section
compares the 2.38.2-4/-5 single-file build with the installed 2.38.2-7 (the
2.38.2-6 runtime plus the absolute interpreter selection). The reference is
direnv v2.38.2 built from the read-only `upstream/` clone at tag `v2.38.2`
(commit `28a73d1`) with Go 1.27.4 and `CGO_ENABLED=0`.

Reproduce the startup floor and the export/xonsh tables with:

```bash
(cd upstream && CGO_ENABLED=0 go build -o /tmp/direnv-real .)
tools/benchmark.sh --reference /tmp/direnv-real --xonsh
```

The script builds its own scratch tree and XDG directories (the user's direnv
data is not touched) and prints Markdown in the layout below. Under MSYS2, pass
the native reference instead (`--reference /path/to/native/direnv.exe`).

Targets for later changes: **< 250 ms** for the common `cd` (A, D, D2, E) and
**< 1 s** for a project load (B).

### Omarchy (native Linux)

- Omarchy / Arch Linux, kernel 7.2.15-4-omarchy
- Python 3.14.8 (`/usr/bin/python3`)
- GNU bash 5.3.20
- xonsh 0.24.2
- Clone: the working tree of the released `2.38.2-6` build, with #21 (lazy
  imports) and #22 (the `bin/direnv` launcher imports `lib/direnv/main.py`,
  whose bytecode is precompiled). The `2.38.2-5` single-file build is the
  baseline column below
- Reference: direnv v2.38.2 built with Go 1.27.4 (`CGO_ENABLED=0`), native
  Linux binary
- Measured 2026-11-30 / 2026-12-01

#### Evolution of the floor and the scenarios

| Measurement | 2.38.2-5 (released) | #21 | 2.38.2-6 (released) | real direnv |
| --- | ---: | ---: | ---: | ---: |
| `direnv version` (floor) | 47 | 23 | 9 | 1 |
| A: no `.envrc`, no state | 47 | 24 | 9 | 1 |
| B: authorized `.envrc`, first load | 196 | 128 | 75 | 11 |
| C: unauthorized `.envrc` | 47 | 31 | 18 | 1 |
| D: unchanged `.envrc`, state loaded | 47 | 31 | 18 | 1 |
| D2: inherited `.envrc` from a subdirectory | 47 | 31 | 18 | 1 |
| E: unload | 46 | 31 | 18 | 1 |
| xonsh: enter a project | 220 | 156 | 98 | — |
| xonsh: leave a project | 72 | 57 | 43 | — |
| xonsh: warm subdirectory | 72 | 55 | 42 | — |
| xonsh: no `.envrc` | 71 | 47 | 33 | — |
| xonsh: first `cd` | 220 | 155 | 97 | — |

Medians in ms. `2.38.2-6` (the last clone column, measured after #21 and
#22) improves every scenario over the released `2.38.2-5`: the floor and
scenario A fall by ~81% (47 → 9 ms), the first load by ~62% (196 → 75 ms),
the other `export` scenarios by ~62% (~47 → ~18 ms), and the xonsh `cd`
transitions by 40-56% (220 → 98 ms entering a project, 72 → 43 ms leaving
it). No scenario regressed. #21 made the startup imports lazy (the floor
fell by the compile and import cost); #22 stopped recompiling the source on
every start by shipping the module with precompiled bytecode.

The savings multiply in scenario B: each `.envrc` load runs the clone about
three times — the parent process, plus two nested invocations made by
`stdlib.sh` (`watch_file` calls `direnv watch` and `__main__` dumps the
environment with `direnv dump` at exit). Traced with `strace`, the nested
calls dominate the bash child: in the 2.38.2-5 layout each nested invocation
paid the ~14 ms compile again, so #22 saves ~42 ms in B rather than ~14.
These nested calls are the same for the real direnv, which is why its B is
only 11 ms.

#### Startup floor (after #22)

| Command | min | median | max |
| --- | ---: | ---: | ---: |
| `bash -c :` | 0 | 0 | 0 |
| `python3 -c pass` | 7 | 7 | 9 |
| `python3 -c "import ..."` (the eager imports removed by #21) | 30 | 31 | 33 |
| `python3 -c "compile(...)"` (the implementation source only) | 10 | 10 | 12 |
| `python3 <clone> version` | 9 | 9 | 9 |
| `direnv version` (through the shebang) | 8 | 8 | 9 |

Re-measured 2026-12-06 on the same machine with the modular layout (20 runs,
the `tools/benchmark.sh` default). The floor is the interpreter start (~8 ms)
plus the launcher (~1 ms to import the precompiled module). The import row is
the eager imports removed by #21, kept as a reference point; the compile row is
the cost #22 removed and now measures the modular entry point
`lib/direnv/main.py` (10 ms, down from 23 ms for the old single-file module).

#### `export` by scenario (after #22)

| Scenario | clone | real direnv v2.38.2 |
| --- | ---: | ---: |
| A: no `.envrc`, no state | 9 (9-10) | 1 (0-1) |
| B: authorized `.envrc`, first load | 75 (73-76) | 11 (10-11) |
| C: unauthorized `.envrc` | 18 (17-19) | 1 (1-1) |
| D: unchanged `.envrc`, state loaded | 18 (17-19) | 1 (1-1) |
| D2: inherited `.envrc` from a subdirectory | 18 (17-19) | 1 (1-1) |
| E: unload | 18 (17-19) | 1 (1-1) |

Median (min-max), milliseconds. Scenario A runs in a directory outside any
tree that contains `.envrc`. The common cases are at or near the startup
floor; a first load is bash-dominated (the two nested clone invocations plus
the `.envrc` evaluation).

#### `cd` latency in xonsh (after #22)

Hook installed with `execx($(direnv hook xonsh))`, xonsh 0.24.2, 20 runs:

| Transition | min | median | max |
| --- | ---: | ---: | ---: |
| Enter a project (load) | 96 | 98 | 101 |
| Leave a project (unload) | 42 | 43 | 44 |
| Between two project subdirectories (warm) | 40 | 42 | 44 |
| Between two directories with no `.envrc` | 31 | 33 | 33 |
| First `cd` after starting xonsh (load, 20 separate shells) | 96 | 97 | 102 |

The hook adds ~20-25 ms over the corresponding `export` scenario (98 vs
75 ms for a load, 33 vs 9 ms for no-`.envrc`). All common transitions are
within the < 250 ms target and the load within the < 1 s target. The first
`cd` is not measurably slower than a warm load; "first cd" means the first
one after starting xonsh, with the stdlib cache already warm.

#### Prototype comparison for #22

Both ways to avoid recompiling the source were measured before choosing
(same code, same machine, 20 runs):

| Variant | floor | A | B |
| --- | ---: | ---: | ---: |
| `bin/direnv` launcher + `lib/direnv/main.py` + precompiled `.pyc` | 9 | 9 | 74 |
| zipapp with `__main__.pyc` and `direnv_mod.pyc` inside | 11 | 12 | 82 |
| source script (pre-#22) | 23 | 23 | 129 |

The zipapp is consistently 2-4 ms slower at the floor (zipimport reads and
inflates the archive on every start) and slower again in B. It was therefore
not used. The launcher + module layout ships the source and its `.pyc`
(`python3 -m compileall` in both PKGBUILDs), keeps a plain directory that
`stdlib_text()` and the tests can locate, and the launcher resolves the
module next to itself (`bin/../lib` in the checkout, `/usr/lib/direnv` when
installed).

### MSYS2 (msys)

- Windows 11 build 26300, MSYS2 `msys2-runtime` 3.6.12, `MSYSTEM=MSYS`
- msys Python 3.14.10 (`/usr/bin/python3`)
- GNU bash 5.3.20 (msys)
- xonsh 0.25.0 (msys)
- Clone: installed `direnv` 2.38.2-7 (the 2.38.2-6 runtime plus the absolute
  interpreter selection); the baseline is the 2.38.2-4/-5 single-file build
- Reference: direnv v2.38.2 built as a native Windows exe with UCRT64 Go
  1.27.4 (`CGO_ENABLED=0`)
- WSL2 cross-check (historical, not the native Omarchy baseline): Arch Linux
  clone copied from the working tree to `/tmp` (ext4), kernel
  6.18.58.1-microsoft-standard-WSL2, Python 3.14.10, GNU bash 5.3.20
- Measured 2026-12-01 (2.38.2-7); the 2.38.2-4/-5 baseline was measured
  2026-11-30

The MSYS2 machine was not otherwise idle; no run was discarded.

#### Evolution of the floor and scenarios

| Measurement | 2.38.2-4/-5 | 2.38.2-7 | native reference |
| --- | ---: | ---: | ---: |
| `direnv version` (floor) | 165 | 45 | — |
| A: no `.envrc`, no state | 164 | 46 | 26 |
| B: authorized `.envrc`, first load | 760 | 415 | 225 |
| C: unauthorized `.envrc` | 166 | 78 | 25 |
| D: unchanged `.envrc`, state loaded | 166 | 74 | 26 |
| D2: inherited `.envrc` from a subdirectory | 165 | 74 | 28 |
| E: unload | 164 | 73 | 27 |
| xonsh: enter a project | 780 | 415 | — |
| xonsh: leave a project | 197 | 106 | — |
| xonsh: warm subdirectory | 201 | 108 | — |
| xonsh: no `.envrc` | 197 | 74 | — |
| xonsh: first `cd` | 775 | 419 | — |

Medians in ms. The 2.38.2-7 column is the installed package measured with
`tools/benchmark.sh --reference ... --xonsh`; the native reference is the
same v2.38.2 build (UCRT64 Go 1.27.4) in both runs. The 2.38.2-7 build cuts
the floor and scenario A by ~73% (165/164 → 45/46 ms), the first load by 45%
(760 → 415 ms), the other `export` scenarios by 53-55% (~166 → ~74 ms), and
the xonsh transitions by 46-62% (enter 780 → 415 ms, leave 197 → 106 ms, no
`.envrc` 197 → 74 ms). No scenario regressed. Against the native reference,
B drops from 3.6× in the old baseline (760 vs 210 ms) to 1.8× in this run
(415 vs 225 ms).

The gains come from the 2.38.2-6 proposal and the 2.38.2-7 interpreter fix:

- #21 made the startup imports lazy. Importing the old eager set still takes
  124 ms against 42 ms for a bare interpreter (82 ms over the bare
  interpreter), but the clone no longer pays it on every start.
- #22 stopped compiling the 80 KB source on every start: the compile row is
  76 ms, and the launcher imports the precompiled module instead (45 ms
  through the shebang, 3 ms over the bare interpreter).
- Each `.envrc` load runs the clone about three times (the parent process,
  the `direnv watch` from `watch_file`, and the `direnv dump` at exit), so
  the per-start savings multiply: B falls by 345 ms, close to three times the
  120 ms floor saving.
- The absolute `#!/usr/bin/python3` shebang (2.38.2-7) removed the `env`
  process from every start. In 2.38.2-4/-5 `direnv version` was 165 ms
  against 155 ms for `python3 /usr/bin/direnv version`; in 2.38.2-7 the two
  rows are 45 and 46 ms, within noise.

#### Startup floor (2.38.2-7)

| Command | min | median | max |
| --- | ---: | ---: | ---: |
| `bash -c :` | 22 | 23 | 30 |
| `python3 -c pass` | 38 | 42 | 56 |
| `python3 -c "import ..."` (the eager imports removed by #21) | 120 | 124 | 133 |
| `python3 -c "compile(...)"` (the implementation source only) | 74 | 76 | 90 |
| `python3 <clone> version` | 43 | 46 | 50 |
| `direnv version` (through the shebang) | 43 | 45 | 53 |

The floor is the interpreter start (~42 ms) plus the launcher (~3 ms). The
import row is the eager imports removed by #21, kept as a reference point; the
compile row is the cost #22 removed. The absolute shebang is within noise of
the explicit interpreter (45 vs 46 ms).

#### `export` by scenario (2.38.2-7)

| Scenario | clone | native reference |
| --- | ---: | ---: |
| A: no `.envrc`, no state | 46 (44-51) | 26 (22-37) |
| B: authorized `.envrc`, first load | 415 (395-458) | 225 (199-261) |
| C: unauthorized `.envrc` | 78 (76-82) | 25 (24-40) |
| D: unchanged `.envrc`, state loaded | 74 (69-84) | 26 (22-30) |
| D2: inherited `.envrc` from a subdirectory | 74 (70-82) | 28 (24-39) |
| E: unload | 73 (70-82) | 27 (24-41) |

Median (min-max), milliseconds. Scenario A runs in a directory outside any
tree that contains `.envrc`. A is at the floor (46 ms), so the early return
in `cmd_export` still avoids bash. C/D/D2/E sit ~30 ms above the floor
because they inspect the authorization record and the watches; all are far
below the 250 ms target. B is 415 ms: about three times the floor plus the
bash child, and still under the 1 s target. The remaining gap to the native
reference is the Cygwin process/fork path: the historical WSL2 cross-check
was 54 ms for A and 221 ms for B, close to the native reference, so the cost
is specific to MSYS2.

#### `cd` latency in xonsh (2.38.2-7)

Hook installed with `execx($(direnv hook xonsh))`, xonsh 0.25.0, 20 runs:

| Transition | min | median | max |
| --- | ---: | ---: | ---: |
| Enter a project (load) | 405 | 415 | 463 |
| Leave a project (unload) | 103 | 106 | 109 |
| Between two project subdirectories (warm) | 104 | 108 | 117 |
| Between two directories with no `.envrc` | 71 | 74 | 84 |
| First `cd` after starting xonsh (load, 20 separate shells) | 400 | 419 | 436 |

The hook adds ~30 ms to the transitions that only unload or check (leave
106 ms vs export E 73 ms, warm 108 vs D2 74, no `.envrc` 74 vs A 46); on a
load it is within noise (415 vs B 415). The first `cd` is not measurably
slower than a warm load; "first cd" means the first one after starting
xonsh, with the stdlib cache already warm.

### Runtime serialization prototype on Omarchy (#59)

Measured 2026-12-04 with `tools/benchmark.sh -n 20`, back to back on the same
machine and with the same scratch layout; no run was discarded. The baseline is
the installed `direnv` 2.38.2-14 (`/usr/bin/direnv`), byte-identical to `main`
at `3fb78c7`: `bin/direnv`, `lib/direnv/main.py` and `stdlib.sh` were verified
by sha256. The prototype is `proto-watch-protocol` at `3f30f73`, which replaces
the `direnv watch` and `direnv dump json` subprocesses with file channels and
uses `#!/usr/bin/python3 -S` plus fixed cache paths. POSIX was measured with
`DIRENV_RUNTIME=posix DIRENV_POSIX_SH=/usr/bin/dash`.

Environment:

- Omarchy / Arch Linux, kernel 7.2.15-4-omarchy, x86_64
- Python 3.14.8 (`/usr/bin/python3`)
- GNU bash 5.3.20(1)-release
- Dash 0.5.13.4-1 (`/usr/bin/dash`)
- xonsh 0.24.2 installed, but the xonsh hook was not part of this comparison

Values are `min / median / max` in milliseconds; the median is the lower
middle value of an even run series.

| Scenario | baseline bash | baseline posix | prototype bash | prototype posix |
| --- | ---: | ---: | ---: | ---: |
| `version` (floor) | 11 / 11 / 11 | 11 / 11 / 12 | 8 / 8 / 11 | 8 / 8 / 8 |
| A: no `.envrc`, no state | 18 / 19 / 19 | 18 / 18 / 19 | 13 / 13 / 16 | 13 / 13 / 14 |
| B: authorized `.envrc`, first load | 101 / 102 / 104 | 96 / 97 / 99 | 48 / 49 / 53 | 46 / 46 / 47 |
| C: unauthorized `.envrc` | 24 / 25 / 25 | 24 / 25 / 25 | 19 / 20 / 20 | 19 / 19 / 20 |
| D: unchanged `.envrc`, state loaded | 23 / 25 / 25 | 24 / 24 / 25 | 19 / 19 / 20 | 19 / 19 / 20 |
| D2: inherited `.envrc` from a subdirectory | 24 / 24 / 26 | 23 / 24 / 25 | 19 / 19 / 20 | 19 / 19 / 20 |
| E: unload | 24 / 24 / 26 | 25 / 25 / 25 | 19 / 19 / 20 | 19 / 20 / 20 |

Verdict: **proceed with the protocol, but do not tag a release from this
prototype.** No scenario regressed in either runtime. On the median, the first
load falls from 102 to 49 ms with Bash (-52%) and from 97 to 46 ms with POSIX
(-53%); the floor falls from 11 to 8 ms and the other scenarios from 23-25 to
19-20 ms. A, D, D2 and E remain well under the 250 ms target and B under the
1 s target. The 91 project tests pass on the prototype. The prototype is a
throwaway branch, so the final implementation (#57, #58) must be measured
again with the same method before the release decision (#60).

#### Final implementation on Omarchy (#60)

Measured 2026-12-04 with `tools/benchmark.sh -n 20 -r /usr/bin/direnv`, back to
back on the same machine after the prototype was consolidated into `next` and
the review and escaping fixes were merged. No run was discarded. The escaping
ports were later reverted for the upstream-parity `v2.38.2-15` release; they do
not touch the bash/posix export paths measured here. The baseline is the
installed `direnv` 2.38.2-14; the final rows are the tip of `next`. Bash
is the default runtime; POSIX used `DIRENV_RUNTIME=posix
DIRENV_POSIX_SH=/usr/bin/dash`. Environment: Omarchy, kernel
7.2.15-4-omarchy, Python 3.14.8, GNU bash 5.3.20 and dash 0.5.13.4. The
`version` floor was timed separately (the `-r` comparison covers export only).

Values are `min / median / max` in milliseconds.

| Scenario | baseline bash | final bash | baseline posix | final posix |
| --- | ---: | ---: | ---: | ---: |
| `version` (floor) | 11 / 11 / 11 | 8 / 8 / 8 | 11 / 11 / 12 | 8 / 8 / 9 |
| A: no `.envrc`, no state | 18 / 18 / 19 | 13 / 13 / 14 | 17 / 18 / 18 | 13 / 13 / 14 |
| B: authorized `.envrc`, first load | 100 / 102 / 104 | 45 / 45 / 47 | 95 / 97 / 101 | 42 / 43 / 43 |
| C: unauthorized `.envrc` | 24 / 25 / 25 | 19 / 20 / 20 | 24 / 25 / 26 | 19 / 19 / 20 |
| D: unchanged `.envrc`, state loaded | 24 / 25 / 26 | 19 / 19 / 20 | 23 / 24 / 25 | 19 / 19 / 20 |
| D2: inherited `.envrc` from a subdirectory | 24 / 25 / 25 | 19 / 19 / 20 | 25 / 25 / 25 | 19 / 19 / 20 |
| E: unload | 24 / 24 / 25 | 19 / 19 / 20 | 25 / 25 / 26 | 19 / 19 / 21 |

On the median the first load falls from 102 to 45 ms with Bash (-56%) and from
97 to 43 ms with POSIX (-56%); no scenario regressed. These numbers supersede
the prototype table for the release decision in #60; the README's ~45 ms first
load refers to this run. The charts and tables in
`docs/planning/benchmark-baseline-vs-next.md` and
`docs/planning/benchmark-upstream-vs-next.md` use the same medians.

#### Against upstream direnv (Go)

The same prototype was also measured against the real direnv, built from the
read-only `upstream/` clone at tag `v2.38.2` (`28a73d1`) with Go 1.27.4 and
`CGO_ENABLED=0`. Both binaries were run back to back on 2026-12-04 with
`tools/benchmark.sh -n 20 --reference /tmp/opencode/direnv-upstream`, once with
the Bash runtime and once with the POSIX runtime (`DIRENV_RUNTIME=posix`,
`DIRENV_POSIX_SH=/usr/bin/dash`). No run was discarded. The prototype code is
still `3f30f73` (HEAD `5cfee98` only adds documentation).

Values are `min / median / max` in milliseconds. The upstream `version` row is
not printed by the script (the startup-floor table applies to the Python clone
only); the separately timed reference floor is 1 ms.

| Scenario | upstream (Go) | prototype bash | prototype posix |
| --- | ---: | ---: | ---: |
| A: no `.envrc`, no state | 1 / 1 / 1 | 13 / 13 / 14 | 13 / 13 / 14 |
| B: authorized `.envrc`, first load | 10 / 11 / 12 | 48 / 49 / 50 | 45 / 46 / 47 |
| C: unauthorized `.envrc` | 1 / 1 / 2 | 19 / 20 / 20 | 19 / 20 / 20 |
| D: unchanged `.envrc`, state loaded | 1 / 1 / 1 | 19 / 19 / 20 | 19 / 20 / 20 |
| D2: inherited `.envrc` from a subdirectory | 1 / 1 / 1 | 19 / 19 / 20 | 19 / 19 / 20 |
| E: unload | 1 / 1 / 1 | 19 / 19 / 20 | 19 / 19 / 20 |

The two reference passes differed by 1 ms on C (max 2 ms in the Bash pass, 1 ms
in the POSIX pass); the upstream row above uses the higher value.

On the median, the prototype is 13-20x slower than upstream on every path that
does not load state, and 4.5x (Bash) or 4.2x (POSIX) slower on the first load.
The released clone was ~9x slower on B (102 vs 11 ms), so the protocol roughly
halves the gap to the native binary. Upstream also launches `direnv watch` and
`direnv dump json`, but they are Go processes at the 1 ms floor; their cost is
large only on MSYS2. On Omarchy the remaining Python gap is the ~8 ms
interpreter start plus the evaluation work, which this protocol does not
remove. All ratios are lower bounds because upstream sits at the timer floor.

#### Cache location: disk vs tmpfs

The prototype writes `direnv-proto-watch-<pid>` and `direnv-proto-dump-<pid>`
into `$XDG_CACHE_HOME/direnv` (`~/.cache/direnv` by default), not into `/tmp`.
On Omarchy `/tmp` is a 16 GB tmpfs while `~/.cache` is on btrfs. The earlier
Omarchy runs in this section already had the cache in RAM: the benchmark
scratch was created under `/tmp/opencode`, so `XDG_CACHE_HOME` pointed into
tmpfs.

To isolate the effect, the two paths were temporarily changed to `/tmp` and
measured against the unpatched code with the scratch on btrfs in both cases
(`tools/benchmark.sh -n 20`, back to back, 2026-12-04). The patch was reverted
afterwards; no prototype code changed. Values are `min / median / max` in ms.

| Scenario | disk / bash | `/tmp` / bash | disk / posix | `/tmp` / posix |
| --- | ---: | ---: | ---: | ---: |
| A: no `.envrc`, no state | 13 / 13 / 14 | 13 / 13 / 14 | 13 / 13 / 13 | 13 / 13 / 14 |
| B: authorized `.envrc`, first load | 50 / 51 / 55 | 50 / 50 / 51 | 46 / 46 / 47 | 46 / 46 / 47 |
| C: unauthorized `.envrc` | 19 / 19 / 21 | 19 / 20 / 20 | 19 / 20 / 20 | 19 / 20 / 20 |
| D: unchanged `.envrc`, state loaded | 19 / 19 / 20 | 19 / 20 / 20 | 18 / 19 / 20 | 19 / 19 / 20 |
| D2: inherited `.envrc` from a subdirectory | 19 / 19 / 20 | 19 / 19 / 20 | 19 / 19 / 20 | 19 / 19 / 20 |
| E: unload | 19 / 20 / 20 | 19 / 19 / 20 | 19 / 19 / 20 | 19 / 20 / 20 |

The medians are identical for POSIX and differ by 1 ms for Bash on B; every
other scenario is unchanged. Placing the small dump and watch files in RAM has
no measurable gain: they are written and read once, and the page cache already
keeps them in memory. The XDG cache location is therefore kept.

## Known differences

- The upstream suite is not modified: `tests/upstream/test` is a verbatim copy
  of `test/` from the tracked tag.
- Go tests (`go test`, `go fmt`) do not apply to this clone. Go is only needed
  to build the reference direnv for this baseline; it is not a dependency of
  the clone.
- No platform-specific failures were observed on Linux. MSYS2/Windows-specific
  cases are recorded in the MSYS2 section above: symlink emulation, process
  startup performance, `.exe` command lookup, and the PowerShell hook (the
  upstream `.ps1` suite runs with pwsh 7.2+ on Linux; the MSYS2 `direnv` is a
  POSIX launcher, so PowerShell on Windows would need a launcher shim).
- `uv` 0.13.x prints `warning: No requires-python value found in the workspace.
  Defaulting to >=3.14.` during the upstream `layout_uv` and `uv-layout`
  scenarios. It is emitted by `uv sync --frozen` from the verbatim `stdlib.sh`
  because the verbatim fixture
  `tests/upstream/test/scenarios/uv-layout/pyproject.toml` declares no
  `requires-python`. The `Using CPython ... interpreter at: /usr/bin/python`
  lines are normal uv output. Both suites still pass; neither the fixture nor
  the stdlib is modified.

## POSIX shell portability

The POSIX runtime is validated against dash by default. On 2026-12-06 the
cross-runtime contract and the full project suite were also run with BusyBox
1.36.1-4 `sh`, exposed as `/tmp/busybox-sh/sh -> /usr/bin/busybox` (the symlink
name must be `sh`: the runtime calls `[path, "-c", ...]` and BusyBox selects its
applet from argv[0]). Both runs passed — the 2 contract scenarios and all 97
project tests — with the same exported values as dash. `DIRENV_POSIX_SH` now
selects the interpreter for the contract tests; see
`docs/posix-stdlib-contract.md` for the command and the validated-shell table.

Two 20-run POSIX benchmark passes, one per shell, found no measurable
performance difference: the export medians agree within 1 ms (A 13 ms, B 43 ms,
C 20 ms, D/D2/E 19-20 ms) and the startup floor is identical (~8 ms). The
interpreter choice is below run-to-run noise; the `v2.38.2-15` gain comes from
the protocol change, not from the shell.

## Modularization (next branch)

**Status:** reference frozen on 2026-12-03 before the first implementation
change. This section is kept separate from the release baselines above, which
are not modified.

This section holds the frozen reference and the results for the incremental
modularization plan in `docs/planning/direnv-review-and-roadmap.md`.

### Method

- Freeze the reference before the first extraction, on the same machine and
  with the same Python used for every comparison run.
- Use `tools/benchmark.sh` for scenarios A, B, C, D, D2 and E, and
  `python3 -X importtime -c 'import direnv.main'` to attribute import cost.
- Use 20 runs per measurement and report min / median / max in milliseconds.
  Discard nothing; the existing Benchmarks section documents the method.
- Gates: < 250 ms for A, D, D2 and E, and < 1 s for B. The < 100 ms `cd`
  aspiration from the old review is not a gate.
### Environment of the frozen reference

- date: 2026-12-03T17:27:51Z
- system: `MSYS_NT-10.0-26300 3.6.12-50c44b7c.x86_64 x86_64`
- shell: `MSYSTEM=MSYS`, GNU bash 5.3.20
- Python: 3.14.10 (`/usr/bin/python3`)
- clone: `next` at `3e0d704`, version 2.38.2; no implementation change yet
- xonsh: xonsh/0.25.0
- runs per measurement: 20; no reference binary (the clone is its own baseline)
- `uv` is not on PATH in this `msys` shell, so the upstream `layout_uv` test was
  skipped by the suite. The zsh, fish, elvish, tcsh, pwsh and murex suites are
  not installed here.
- Comparisons must run in an `msys` shell. Under UCRT64 with the native Python
  the suites fail for platform reasons: bash lookup and symlink privileges.

### Reference (before extraction)

`python3 -X importtime -c 'import direnv.main'` with `PYTHONPATH=lib`:
`direnv.main` self 1866 µs, cumulative 2823 µs; `site` cumulative 7525 µs,
including `_distutils_hack` 2086 µs. Startup floor from `tools/benchmark.sh`:
`python3 -c pass` 35 / 38 / 41 ms, the old eager-import set 111 / 118 / 130 ms,
source compilation 70 / 73 / 78 ms, `python3 <clone> version` 39 / 41 / 44 ms.

| Scenario | min | median | max |
| --- | ---: | ---: | ---: |
| A - no `.envrc` | 39 | 41 | 44 |
| B - project load | 348 | 365 | 400 |
| C - unauthorized | 75 | 78 | 84 |
| D - warm load | 74 | 79 | 85 |
| D2 - warm subdirectory | 75 | 79 | 82 |
| E - warm unload | 75 | 78 | 84 |
| `direnv version` floor | 39 | 41 | 49 |

### Results per phase

| Phase | Suites | A | B | D | D2 | E | Import-time delta | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 - reference | upstream pass; 75 project tests | 39 / 41 / 44 | 348 / 365 / 400 | 74 / 79 / 85 | 75 / 79 / 82 | 75 / 78 / 84 | baseline | frozen |
| 1a - core: constants/errors/logging/diff | upstream pass; 75 project tests | 44 / 50 / 53 | 392 / 403 / 434 | 77 / 84 / 88 | 81 / 85 / 91 | 81 / 84 / 90 | `direnv_mod` 7530 us cumulative (was 2823) | accepted |
| 1b - core: watches | upstream pass; 75 project tests | 46 / 47 / 53 | 387 / 408 / 448 | 79 / 81 / 93 | 77 / 81 / 85 | 78 / 83 / 89 | `direnv_mod` ~7.8 ms cumulative (7747 / 7826 / 7876 us in three runs; one 15995 us outlier) | accepted |
| 1c - core: paths and hashes | upstream pass; 75 project tests | 46 / 47 / 52 | 384 / 397 / 439 | 77 / 79 / 84 | 77 / 80 / 84 | 78 / 81 / 85 | `direnv_mod` 8871 / 9926 / 9237 us cumulative in three runs | accepted |
| 2a - runtime: escaping/stdlib/look_path | upstream pass; 75 project tests | 46 / 49 / 62 | 394 / 404 / 431 | 80 / 82 / 86 | 79 / 82 / 88 | 80 / 83 / 101 | `direnv_mod` 10419 / 10383 / 10579 us cumulative in three runs | accepted |
| 2b - runtime seam and Config/RC | upstream pass; 75 project tests | 48 / 52 / 56 | 415 / 443 / 508 | 87 / 89 / 93 | 84 / 88 / 116 | 83 / 87 / 98 | `direnv_mod` 11457 / 11429 / 12572 us cumulative in three runs | accepted |
| 3 - shell adapters | upstream pass; 75 project tests | 54 / 59 / 63 | 438 / 454 / 480 | 87 / 92 / 100 | 86 / 93 / 110 | 88 / 92 / 98 | `direnv_mod` 12823 / 12721 / 13656 us cumulative in three runs | accepted |
| 4 - commands/CLI | upstream pass; 75 project tests | 57 / 62 / 68 | 460 / 470 / 512 | 89 / 93 / 99 | 90 / 94 / 97 | 90 / 93 / 106 | `direnv_mod` 13642 / 12792 / 13305 us cumulative in three runs | accepted |
| 5 - validation | all available suites green on Linux + MSYS | 57 / 62 / 68 | 460 / 470 / 512 | 89 / 93 / 99 | 90 / 94 / 97 | 90 / 93 / 106 | unchanged (~13 ms) | validated; merge pending approval |

Each cell under A/B/D/D2/E follows the `min / median / max` format in
milliseconds. "Suites" records the acceptance suite and the project tests on
each platform where they run. "Decision" records acceptance, adjustment or
revert for that phase. Phase 0 added `tests/test_core_characterization.py`
(7 tests) covering the environment diff, gzenv, state cleanup, watches and
duration parsing before any core code moves. In phase 2b, an eager `import re`
added only for a postponed annotation raised import time to ~30 ms; removing
it restored ~12 ms. In phase 3, importing all 13 shell adapters at startup
raised it to ~25 ms; the registry now imports each adapter on first use.
Trimming duplicated class bodies out of the generated adapter modules lowered
it again to ~13 ms. In phase 4, an unused dotenv import in the entry point and
a broad import header in every command module briefly raised `cd` latency to
about 120 ms; both were removed, restoring the phase 3 numbers. Import cost
stays under observation at every step.

### Phase 5 cross-platform validation

- WSL2 Arch Linux (native filesystem, Python 3.14.10, bash 5.3.20): stdlib,
  bash, zsh, fish, elv, tcsh, ps1 (PowerShell 7.7.0) and mx all passed; the
  75 project tests also passed.
- MSYS2 `msys`: stdlib, bash, zsh, fish and tcsh passed; the 75 project tests
  passed. Elvish, PowerShell and murex are not installed there and are covered
  by the WSL2 run.
- POSIX runtime with Dash: 91 project tests and the full upstream suite pass
  on the native WSL2 filesystem; MSYS2 with Dash passes as well. The seven
  cross-runtime contract scenarios pass under both the Bash and POSIX
  runtimes. Dash was the only certified interpreter at this phase; BusyBox
  Ash was verified later (1.36.1-4, 2026-12-06; see `posix-stdlib-contract.md`).
  The CI run exposed a real incompatibility: dash
  0.5.12 does not accept the Bash `$'...'` quoting used by dotenv/watch
  snippets, while dash 0.5.13 and MSYS2 dash do. Those internal snippets now
  use a POSIX-safe serialization target with shlex.quote.
- WSL2 export benchmarks (ms, min / median / max): A 15 / 16 / 18,
  B 114 / 126 / 138, C 28 / 30 / 35, D 27 / 29 / 33, D2 27 / 30 / 35,
  E 27 / 30 / 36.
- Running the suite from `/mnt/c` in WSL2 failed only at the 1 s `process-fork`
  check (export ~260 ms there); the same commit passes on the native WSL2
  filesystem, so this is filesystem latency, not a code regression.
- The 1 s `symlink-changed` and `inherit` checks are intermittent on the native
  WSL2 filesystem under load: the same commit fails in roughly one of three
  runs with `'A' == 'B'` or `'world' == 'goodbye'`. Unmodified `next`
  (`7772925`) shows the same failure rate, so this is mtime/timing sensitivity
  in the fixtures, not a regression from the runtime-seam work.
- The back-to-back comparison of the released direnv against the final `next`
  is in `docs/planning/benchmark-baseline-vs-next.md`: the first load falls by
  56% in both runtimes and no scenario regresses.
- The comparison against the native Go reference (upstream `v2.38.2`) on
  Omarchy is in `docs/planning/benchmark-upstream-vs-next.md`: the clone is
  8-20x slower on the paths without state and ~4x on a first load.
- Commit `abbf274` applies `ruff format` to all Python sources except the
  verbatim upstream tests. Both suites were re-run green on MSYS2 and WSL2;
  benchmark medians stayed in the same range (one noisy run showed higher
  maxima, the following run returned to the previous values).
- The entry point moved from `lib/direnv_mod.py` to `lib/direnv/main.py`, with
  the launcher importing `direnv.main`. Suites were re-run green on both
  platforms; MSYS2 medians after the move: A 65/68/74 ms, B 497/520/564 ms,
  still inside the frozen targets.
- A back-to-back pre/post check on MSYS2 (`b0bb6b9` vs `e38dc88`, two series
  each) showed medians A 64-65 -> 68 ms, B 495-509 -> 510-518 ms and C/D/D2/E
  86-98 -> 101-104 ms: a small but consistent 4-12 ms shift, most likely the
  extra package import. It does not breach any gate. The clone-only change
  bumps `pkgrel` from 10 to 11 in both PKGBUILDs; the tarball checksum is
  unchanged because the packed files and their commit mtime did not change.
- An import cleanup removed 129 unused imports and made `Config` lazy.
  `import direnv.main` dropped from ~13.4 ms to ~8.9 ms cumulative on MSYS2,
  while export medians stayed in the same range, so the small layout delta is
  not explained by eager imports. `ruff check --select F401 lib` is clean.
