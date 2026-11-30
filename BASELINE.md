# BASELINE — upstream acceptance suite

## Environment

- Omarchy / Arch Linux, kernel 7.2.15
- Python 3.14.8 (`/usr/bin/python3`)
- GNU bash 5.3.20
- Go 1.27.4 (installed with mise); used only to build the reference direnv
- Ruby 3.4.10 and uv 0.13.10 installed (so `ruby-layout` and `uv-layout` run)
- fish 4.9.3, elvish 0.21.0, zsh 5.9.2, and tcsh 6.24.16 installed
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
| project tests (`python -m unittest discover tests`) | — | 30 tests pass; the real xonsh hook integration runs when a working xonsh is on PATH |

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
| project tests (`python -m unittest discover tests`) | — | 30 tests pass |
| fish, elvish, zsh, tcsh suites | not run (shells not installed; optional under MSYS2) | not run (shells not installed) |

The reference failures are expected and are the reason this repository
exists: upstream direnv is a native Windows binary, and a native binary
cannot interoperate with an MSYS shell (PATH conversion, POSIX FIFOs). The
clone is a Cygwin program (msys Python), so it behaves like a native msys
tool and passes the same suite the real direnv passes on Linux.

### Benchmarks

Method: 20 runs per measurement in an `msys` shell, timing with
`$EPOCHREALTIME` and reporting min / median / max in milliseconds (the median
is the lower middle value for the 20-run series). Each series uses the same
checkout and Python. The clone is the installed `direnv` 2.38.2-4 build (its
`sha256` matches `bin/direnv`); the runtime code is unchanged in 2.38.2-5.
The native
reference is the same v2.38.2 source built as a Windows executable with
UCRT64 Go 1.27.4 (`CGO_ENABLED=0`). The Linux column is a WSL2 Arch Linux
clone copied from the working tree to `/tmp` (ext4), not the native Omarchy
baseline: kernel 6.18.58.1-microsoft-standard-WSL2, Python 3.14.10, GNU bash
5.3.20. The machine was not otherwise idle; no run was discarded, and the
maxima include occasional background-load outliers. The stdlib cache was warm
for every series; the first load after clearing `XDG_CACHE_HOME` was not
measured separately. Reproduce the tables with:

```bash
tools/benchmark.sh --reference /path/to/native/direnv.exe --xonsh
```

The script builds its own scratch tree and XDG directories (the user's direnv
data is not touched) and prints Markdown in the layout below.

Targets for later changes: **< 250 ms** for the common `cd` (A, D, D2, E) and
**< 1 s** for a project load (B).

#### Startup floor

| Command | min | median | max |
| --- | ---: | ---: | ---: |
| `bash -c :` | 19 | 20 | 21 |
| `python3 -c pass` | 36 | 38 | 42 |
| `python3 -c "import ..."` (the modules `bin/direnv` imports) | 114 | 119 | 125 |
| `python3 /usr/bin/direnv version` | 150 | 155 | 162 |
| `direnv version` (through the shebang) | 159 | 165 | 171 |

Compiling the 80 KB `bin/direnv` script alone
(`compile(open(...).read(), ...)`) takes about 71 ms median, and importing the
startup modules about 80 ms over a bare interpreter. Together they account for
most of the ~165 ms floor; the command dispatch itself is negligible.

#### `export` by scenario

| Scenario | MSYS2 clone | Linux clone (WSL2) | native reference (Windows) |
| --- | ---: | ---: | ---: |
| A: no `.envrc`, no state | 164 (158-172) | 54 (51-64) | 23 (21-26) |
| B: authorized `.envrc`, first load | 760 (752-787) | 221 (212-236) | 210 (184-232) |
| C: unauthorized `.envrc` | 166 (161-171) | 52 (50-56) | 23 (22-40) |
| D: unchanged `.envrc`, state loaded | 166 (162-175) | 52 (50-58) | 23 (21-39) |
| D2: inherited `.envrc` from a subdirectory | 165 (161-176) | 52 (48-57) | 23 (22-39) |
| E: unload | 164 (159-172) | 52 (50-57) | 23 (21-39) |

Median (min-max), milliseconds. Scenario A runs in a directory outside any
tree that contains `.envrc`.

The ~0.83 s figure in the previous performance note is scenario B (first load
or reload), not the cost of every `cd`. The no-`.envrc`, unchanged and unload
cases are ~0.16 s, essentially the `direnv version` floor: the early return in
`cmd_export` is working. The fast path is already at the floor (A 164 ms vs
`direnv version` 165 ms), so the fast-path issue is closed by the data rather
than by a code change.

Scenario B is ~760 ms on MSYS2, against ~210 ms for the native reference. The
`.envrc` content is just `export FOO=bar`, so the difference is not the clone's
parsing work: the remaining gap points to the Cygwin process/fork path used to
start bash from the Python process. The Linux clone loads in ~221 ms, close to
the native reference, which confirms the cost is specific to MSYS2.

A shell-hook pre-check could avoid starting the clone at all when there is no
`.envrc` and no `DIRENV_DIFF`, but it would duplicate discovery logic and is a
separate change; the benchmark does not justify changing the clone's fast path.

#### `cd` latency in xonsh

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

### Platform notes

- Symlinks: MSYS2 copies the symlink target by default instead of creating a
  symlink, which breaks the upstream `symlink-changed` test (a copy keeps the
  target's mtime) and the symlink fixtures of the project tests.
  `tools/run-upstream-tests.sh` and `tests/test_direnv.py` export
  `MSYS=winsymlinks:sys` on cygwin to request real Cygwin symlinks; the
  variable is ignored on Linux.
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
