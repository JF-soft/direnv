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
environment. Development and validation currently run on Linux; the baseline
against the real direnv on MSYS2 is still pending for the Windows stage.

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
| project tests (`python -m unittest discover tests`) | — | 26 tests pass |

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

## Known differences

- The upstream suite is not modified: `tests/upstream/test` is a verbatim copy
  of `test/` from the tracked tag.
- Go tests (`go test`, `go fmt`) do not apply to this clone. Go is only needed
  to build the reference direnv for this baseline; it is not a dependency of
  the clone.
- No platform-specific failures were observed on Linux. MSYS2/Windows-specific
  cases (for example paths containing `\b`/`\r`, `cygpath`, `.exe`
  executables, and PowerShell) will be addressed in the Windows stage.
