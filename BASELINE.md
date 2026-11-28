# BASELINE — upstream acceptance suite

## Environment used for this first stage (Linux)

- Omarchy / Arch Linux, kernel 7.2.15
- Python 3.14.8 (`/usr/bin/python3`)
- Arch Bash 5.x
- Ruby and uv installed (so `ruby-layout` and `uv-layout` run)
- fish 4.9.3, elvish 0.21.0, zsh 5.9.2, and tcsh 6.24.16 installed (their
  validation runs)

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
| zsh validation (manual; upstream has no zsh tests) | `hook zsh` is byte-equal to the upstream template modulo the self-path substitution; `eval "$(direnv hook zsh)"` + load/unload/reload in a real `zsh -f -i` session, including values with hex escapes (`\x1f`), quotes, backslashes, and newlines (zsh 5.9.2) |
| tcsh validation (manual; the upstream tcsh test is broken and commented out) | hook + load/unload/reload in a real `tcsh -f -i` session (tcsh 6.24.16); escape is byte-equal to upstream. Newlines inside values reach tcsh as `n` — inherited from the upstream escape, which emits `\n` that tcsh does not honor on the command line |
| project tests (`python -m unittest discover tests`) | pass |

## Known differences

- The upstream suite was not modified.
- Go tests (`go test`, `go fmt`) do not apply to this clone.
- No platform-specific failures were observed on Linux. MSYS2/Windows-specific
  cases (for example paths containing `\b`/`\r`, `cygpath`, `.exe` executables,
  and PowerShell) will be addressed in the Windows stage.
- In tcsh, newlines inside environment values are not preserved (they reach
  the variable as `n`). The upstream Go implementation behaves identically; it
  is a limitation of tcsh's command-line escape handling, not a divergence of
  this clone.
