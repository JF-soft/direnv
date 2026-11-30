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
not measured separately. The clone is `bin/direnv` 2.38.2 from the working
tree; the Omarchy numbers were measured after the lazy-import change (#21),
the MSYS2 numbers come from the 2.38.2-4 package, before it. The reference is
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
- Clone: `bin/direnv` 2.38.2 from the working tree, with the lazy imports of
  #21 (the installed 2.38.2-5 package is the build before it)
- Reference: direnv v2.38.2 built with Go 1.27.4 (`CGO_ENABLED=0`), native
  Linux binary
- Measured 2026-11-30

#### Startup floor

| Command | min | median | max |
| --- | ---: | ---: | ---: |
| `bash -c :` | 0 | 0 | 0 |
| `python3 -c pass` | 7 | 8 | 8 |
| `python3 -c "import ..."` (the modules `bin/direnv` used to import) | 31 | 32 | 33 |
| `python3 -c "compile(...)"` (the clone script alone) | 23 | 23 | 24 |
| `python3 <clone> version` | 22 | 23 | 24 |
| `direnv version` (through the shebang) | 23 | 23 | 23 |

After #21 (lazy imports, plain classes instead of `dataclasses`, `X | None`
instead of `typing`, bash resolved on first use) the floor fell from 47 ms to
23 ms. What remains is the 7-8 ms interpreter start plus ~15 ms to compile the
80 KB script on every invocation: the deferred modules (`json`, `re`,
`subprocess`, `shutil`, `hashlib`, `tempfile`, `base64`, `zlib`) are no longer
imported by the common paths. The import line still measures the old eager
set, so it is a reference point, not what the clone now imports.

#### `export` by scenario

| Scenario | clone | before #21 | real direnv v2.38.2 |
| --- | ---: | ---: | ---: |
| A: no `.envrc`, no state | 24 (22-25) | 47 (46-48) | 1 (0-1) |
| B: authorized `.envrc`, first load | 128 (127-130) | 196 (192-199) | 11 (10-11) |
| C: unauthorized `.envrc` | 31 (30-32) | 47 (45-49) | 1 (1-1) |
| D: unchanged `.envrc`, state loaded | 31 (31-32) | 47 (46-48) | 1 (1-1) |
| D2: inherited `.envrc` from a subdirectory | 31 (30-32) | 47 (45-48) | 1 (1-1) |
| E: unload | 31 (31-33) | 46 (45-49) | 1 (1-1) |

Median (min-max), milliseconds. Scenario A runs in a directory outside any
tree that contains `.envrc`.

The no-`.envrc` case dropped to 24 ms, the startup floor, because `cmd_export`
returns before any deferred module is needed. The unauthorized, unchanged and
unload cases are ~31 ms: they still parse `DIRENV_WATCHES` and check file
times, which pulls in the gzenv code (`json`, `zlib`, `base64`), but they no
longer pay for `subprocess`, `shutil`, `hashlib`, `tempfile`, `dataclasses` or
`typing`. A first load is ~128 ms, down from ~196 ms; bash and the `.envrc`
evaluation now dominate, as in the native reference at 11 ms. All scenarios
improved by 34-50% and none regressed.

#### `cd` latency in xonsh

Hook installed with `execx($(direnv hook xonsh))`, xonsh 0.24.2, 20 runs:

| Transition | min | median | max | before #21 (median) |
| --- | ---: | ---: | ---: | ---: |
| Enter a project (load) | 151 | 156 | 161 | 220 |
| Leave a project (unload) | 54 | 57 | 58 | 72 |
| Between two project subdirectories (warm) | 54 | 55 | 58 | 72 |
| Between two directories with no `.envrc` | 45 | 47 | 49 | 71 |
| First `cd` after starting xonsh (load, 20 separate shells) | 150 | 155 | 157 | 220 |

The hook adds ~23-28 ms over the corresponding `export` scenario depending on
the case (156 vs 128 ms for a load, 47 vs 24 ms for no-`.envrc`). All common
transitions are within the < 250 ms target and the load within the < 1 s
target. The first `cd` is not measurably slower than a warm load; "first cd"
means the first one after starting xonsh, with the stdlib cache already warm.

### MSYS2 (msys)

- Windows 11 build 26300, MSYS2 `msys2-runtime` 3.6.12, `MSYSTEM=MSYS`
- msys Python 3.14.10 (`/usr/bin/python3`)
- GNU bash 5.3.20 (msys)
- xonsh 0.25.0 (msys)
- Clone: installed `direnv` 2.38.2-4 build (`sha256` matches `bin/direnv`);
  the runtime code is unchanged in 2.38.2-5
- Reference: direnv v2.38.2 built as a native Windows exe with UCRT64 Go
  1.27.4 (`CGO_ENABLED=0`)
- WSL2 cross-check (historical, not the native Omarchy baseline): Arch Linux
  clone copied from the working tree to `/tmp` (ext4), kernel
  6.18.58.1-microsoft-standard-WSL2, Python 3.14.10, GNU bash 5.3.20
- Measured 2026-11-30

The MSYS2 machine was not otherwise idle; no run was discarded.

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
