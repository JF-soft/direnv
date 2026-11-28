# BASELINE — upstream acceptance suite

## Environment used for this first stage (Linux)

- Omarchy / Arch Linux, kernel 7.2.15
- Python 3.14.8 (`/usr/bin/python3`)
- Arch Bash 5.x
- Ruby and uv installed (so `ruby-layout` and `uv-layout` run)
- fish 4.9.3 and elvish 0.21.0 installed (their suites run)
- zsh and tcsh are **not** installed

The original target environment in `AGENTS.md` is the MSYS2 `msys`
environment. This first implementation was developed and validated on Linux
because the project is platform-independent in its initial functionality. The
baseline against the real direnv on MSYS2 is still pending for the Windows
stage.

The baseline against the real direnv could not be run on Linux because Go is
not installed in the environment and the repository rules do not allow adding
external dependencies. Therefore, the results below are the upstream suite run
**directly against the clone**:

```bash
PATH="$PWD/bin:$PATH" bash upstream/test/direnv-test.bash
PATH="$PWD/bin:$PATH" bash upstream/test/stdlib.bash
```

## Results

| Suite | Result |
| --- | --- |
| `test/direnv-test.bash` | passes, exit 0 |
| `test/stdlib.bash` (includes `strict_env_test.bash`) | passes, exit 0; `OK (5 tests)` and `OK` |
| `test/direnv-test.fish` | passes, exit 0 (fish 4.9.3) |
| `test/direnv-test.elv` | passes, exit 0 (elvish 0.21.0) |
| project tests (`python -m unittest discover tests`) | pass, 13 tests |

## Known differences

- The upstream suite was not modified.
- Go tests (`go test`, `go fmt`) do not apply to this clone.
- No platform-specific failures were observed on Linux. MSYS2/Windows-specific
  cases (for example paths containing `\b`/`\r`, `cygpath`, `.exe` executables,
  and PowerShell) will be addressed in the Windows stage.
