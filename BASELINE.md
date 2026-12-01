# BASELINE — upstream acceptance suite

## Environment

- Omarchy / Arch Linux, kernel 7.2.15-4-omarchy
- Python 3.14.8 (`/usr/bin/python3`)
- GNU bash 5.3.20
- Go 1.27.4 (installed with mise); used only to build the reference direnv
- Ruby 3.4.10 and uv 0.13.10 installed (so `ruby-layout` and `uv-layout` run)
- fish 4.9.3, elvish 0.21.0, zsh 5.9.2, and tcsh 6.24.16 installed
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
| project tests (`python -m unittest discover tests`) | — | 31 tests pass; the real xonsh hook integration runs when a working xonsh is on PATH |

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

## Benchmarks

### Method

20 runs per measurement, timing with `$EPOCHREALTIME` and reporting min /
median / max in milliseconds (the median is the lower middle value of an even
run series). No run was discarded; the maxima include occasional
background-load outliers. Each series uses the same checkout and Python, and
the stdlib cache was warm; the first load after clearing `XDG_CACHE_HOME` was
not measured separately. The Omarchy clone is the 2.38.2 working tree that
becomes the 2.38.2-6 release; its numbers were measured after
the lazy-import change (#21) and the precompiled-module change (#22), the
MSYS2 numbers come from the 2.38.2-4 package, before both (the runtime code
is unchanged in 2.38.2-5, and 2.38.2-6 ships #21 and #22). The reference is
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
- Clone: the working tree of the upcoming `2.38.2-6` release, with #21 (lazy
  imports) and #22 (the `bin/direnv` launcher imports `lib/direnv_mod.py`,
  whose bytecode is precompiled). The current release `2.38.2-5` is the
  single-file build shown as the baseline column below
- Reference: direnv v2.38.2 built with Go 1.27.4 (`CGO_ENABLED=0`), native
  Linux binary
- Measured 2026-11-30 / 2026-12-01

#### Evolution of the floor and the scenarios

| Measurement | 2.38.2-5 (released) | #21 | 2.38.2-6 (upcoming) | real direnv |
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
| `python3 -c pass` | 7 | 8 | 8 |
| `python3 -c "import ..."` (the modules direnv_mod imported eagerly before #21) | 31 | 32 | 34 |
| `python3 -c "compile(...)"` (the implementation source only) | 23 | 23 | 24 |
| `python3 <clone> version` | 8 | 9 | 9 |
| `direnv version` (through the shebang) | 9 | 9 | 10 |

The floor is now the interpreter start (~8 ms) plus the launcher (~1 ms to
import the precompiled module). The import row is the eager set before #21,
kept as a reference point; the compile row is the cost #22 removed.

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
| `bin/direnv` launcher + `lib/direnv_mod.py` + precompiled `.pyc` | 9 | 9 | 74 |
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
- Clone: installed `direnv` 2.38.2-4 build (`sha256` matches the released
  `bin/direnv`); the runtime code is unchanged in 2.38.2-5. The upcoming
  2.38.2-6 (with #21 and #22) is not installed here yet: its MSYS2 numbers
  are pending and will be added after the release
- Reference: direnv v2.38.2 built as a native Windows exe with UCRT64 Go
  1.27.4 (`CGO_ENABLED=0`)
- WSL2 cross-check (historical, not the native Omarchy baseline): Arch Linux
  clone copied from the working tree to `/tmp` (ext4), kernel
  6.18.58.1-microsoft-standard-WSL2, Python 3.14.10, GNU bash 5.3.20
- Measured 2026-11-30

The MSYS2 machine was not otherwise idle; no run was discarded.

What 2.38.2-6 will remove on MSYS2, based on this floor: the eager import
row (~80 ms over the bare interpreter, removed by #21) and the ~71 ms spent
compiling the source on every start (removed by #22). Because each `.envrc`
load runs the clone about three times (see the Omarchy section), the
scenario-B saving should be roughly three times the per-start cost; the
floor's 165 ms can approach the ~38 ms interpreter start. Both effects will
be measured with the same protocol when the release is installed.

#### Startup floor (2.38.2-4/-5 build; the 2.38.2-6 numbers are pending)

| Command | min | median | max |
| --- | ---: | ---: | ---: |
| `bash -c :` | 19 | 20 | 21 |
| `python3 -c pass` | 36 | 38 | 42 |
| `python3 -c "import ..."` (the modules direnv_mod imported eagerly before #21) | 114 | 119 | 125 |
| `python3 /usr/bin/direnv version` | 150 | 155 | 162 |
| `direnv version` (through the shebang) | 159 | 165 | 171 |

Compiling the 80 KB source (`lib/direnv_mod.py`, then `bin/direnv`) alone
(`compile(open(...).read(), ...)`) takes about 71 ms median, and importing the
startup modules about 80 ms over a bare interpreter. Together they account for
most of the ~165 ms floor; the command dispatch itself is negligible.

#### `export` by scenario (2.38.2-4/-5 build)

| Scenario | MSYS2 clone | WSL2 cross-check (historical) | native reference (Windows) |
| --- | ---: | ---: | ---: |
| A: no `.envrc`, no state | 164 (158-172) | 54 (51-64) | 23 (21-26) |
| B: authorized `.envrc`, first load | 760 (752-787) | 221 (212-236) | 210 (184-232) |
| C: unauthorized `.envrc` | 166 (161-171) | 52 (50-56) | 23 (22-40) |
| D: unchanged `.envrc`, state loaded | 166 (162-175) | 52 (50-58) | 23 (21-39) |
| D2: inherited `.envrc` from a subdirectory | 165 (161-176) | 52 (48-57) | 23 (22-39) |
| E: unload | 164 (159-172) | 52 (50-57) | 23 (21-39) |

Median (min-max), milliseconds. Scenario A runs in a directory outside any
tree that contains `.envrc`. The WSL2 column was measured from the Windows
host before native Omarchy results were recorded; it is not part of the
Omarchy table above.

The ~0.83 s figure in the previous performance note is scenario B (first load
or reload), not the cost of every `cd`. The no-`.envrc`, unchanged and unload
cases are ~0.16 s, essentially the `direnv version` floor: the early return in
`cmd_export` is working. The fast path is already at the floor (A 164 ms vs
`direnv version` 165 ms), so the fast-path issue is closed by the data rather
than by a code change.

Scenario B is ~760 ms on MSYS2, against ~210 ms for the native reference. The
`.envrc` content is just `export FOO=bar`, so the difference is not the clone's
parsing work: the remaining gap points to the Cygwin process/fork path used to
start bash from the Python process. The WSL2 clone loads in ~221 ms, close to
the native reference, which confirms the cost is specific to MSYS2.

A shell-hook pre-check could avoid starting the clone at all when there is no
`.envrc` and no `DIRENV_DIFF`, but it would duplicate discovery logic and is a
separate change; the benchmark does not justify changing the clone's fast path.

#### `cd` latency in xonsh (2.38.2-4/-5 build)

Hook installed with `execx($(direnv hook xonsh))`, xonsh 0.25.0, 20 runs:

| Transition | min | median | max |
| --- | ---: | ---: | ---: |
| Enter a project (load) | 769 | 780 | 808 |
| Leave a project (unload) | 192 | 197 | 202 |
| Between two project subdirectories (warm) | 194 | 201 | 208 |
| Between two directories with no `.envrc` | 190 | 197 | 204 |
| First `cd` after starting xonsh (load, 20 separate shells) | 757 | 775 | 821 |

The hook adds ~20-35 ms over the corresponding `export` scenario. The first
`cd` is not measurably slower than a warm load; "first cd" means the first one
after starting xonsh, with the stdlib cache already warm.

## Known differences

- The upstream suite is not modified: `tests/upstream/test` is a verbatim copy
  of `test/` from the tracked tag.
- Go tests (`go test`, `go fmt`) do not apply to this clone. Go is only needed
  to build the reference direnv for this baseline; it is not a dependency of
  the clone.
- No platform-specific failures were observed on Linux. MSYS2/Windows-specific
  cases are recorded in the MSYS2 section above: symlink emulation, process
  startup performance, `.exe` command lookup, and PowerShell are handled there
  (PowerShell still pending, see PLANNING.md #9).
