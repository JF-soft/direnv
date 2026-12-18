# direnv (Python clone)

A compatible [direnv](https://github.com/direnv/direnv) clone written in Python,
using only the Python standard library. It loads and unloads environment
variables depending on the current directory, exactly like direnv does: the
program never modifies the environment of the shell that invoked it, it prints
the changes and the shell hook applies them.

`.envrc` files are evaluated by one of two runtimes. The Bash runtime (the
default) uses direnv's own
[`stdlib.sh`](https://github.com/direnv/direnv/blob/master/stdlib.sh), reused
from upstream without modifications, followed by a small clone-owned overlay.
The POSIX runtime evaluates them with `dash` and a separate clone-owned
`stdlib_posix.sh`. Both satisfy the same
[compatibility contract](docs/posix-stdlib-contract.md).

## Status

- The upstream acceptance suites pass without modifications:
  - `test/direnv-test.bash`
  - `test/stdlib.bash` (which includes `strict_env_test.bash`)
  - `test/direnv-test.fish`, `test/direnv-test.elv`, `test/direnv-test.zsh`,
    `test/direnv-test.tcsh`, `test/direnv-test.ps1` (PowerShell 7.2+), and
    `test/direnv-test.mx` (murex)
- `docs/BASELINE.md` records the same suites against the real direnv v2.38.2 on
  Linux; under MSYS2 the native Windows reference fails the platform-specific
  `dotenv_fifo` and `space dir` cases, while the clone passes them.
- `docs/RELEASE-METRICS.md` records the Go reference, the Python/bash/dash
  toolchain and the benchmark tables published with each release.
- `docs/PLANNING.md` tracks the project status and the remaining work: the
  upstream resolution of the escaping defects (#16, #23, #24). `main` and the
  `v2.38.2-15` release keep upstream byte parity, so those fixes live on the
  `escaping-fixes` branch and are applied after upstream resolves them. The
  MSYS2 port is validated (see `docs/BASELINE.md`).
- Startup is fast: 8–9 ms for `direnv version` on Omarchy (real direnv: 1 ms)
  and ~45 ms for a first authorized `.envrc` load with either runtime;
  unmodified `cd` transitions stay under 100 ms with the xonsh hook (see
  `docs/BASELINE.md`, "Benchmarks").

## Requirements

- Python 3.11+ — needed to read `direnv.toml` via `tomllib`. If you do not use
  a TOML configuration file, Python 3.10 also works (`lib/direnv/main.py` only
  imports `tomllib` when a `direnv.toml` or `config.toml` exists).
- `bash` for the default runtime.
- `dash` for the POSIX runtime; there is no fallback to Bash.

Both packages declare `python>=3.11` and `bash` in `depends` (see
`aur/PKGBUILD` and `msys2/PKGBUILD`); `dash` is not a package dependency, so
install it if you use the POSIX runtime. Go is not required to run the clone;
it is only used to build the reference direnv for `docs/BASELINE.md`.

The launcher runs `/usr/bin/python3` explicitly (absolute shebang). Under
MSYS2, `python3` on `PATH` can be the native MinGW Python (UCRT64, MINGW64),
which cannot read the msys mounts or keep POSIX path arguments.
`/usr/bin/python3` is the msys Python in every MSYS2 environment and the
system Python on Linux, so a shared `.bashrc` hook works from all of them.

## Installation

### Arch

The `aur/PKGBUILD` downloads the source tarball from the GitHub releases and
builds the package (`check()` runs the project tests and the required upstream
stdlib/bash suites):

```bash
(cd aur && makepkg -si)
```

To package local changes that are not released yet, generate the tarball first
(it also refreshes the `sha256sums` in the PKGBUILD). Run this from Linux, not
from the Windows checkout:

```bash
tools/make-dist.sh
(cd aur && makepkg -si)
```

### MSYS2 (MSYS environment)
Make sure you have installed the `base-devel` package:

```bash
pacman -S base-devel
```

The `msys2/PKGBUILD` consumes the same release tarball and installs the same
layout under `/usr`. Build it from an `MSYSTEM=MSYS` shell, not from UCRT64 or
another MinGW environment:

```bash
(cd msys2 && makepkg -si)
```

`bsdtar` (makepkg's extractor) cannot create the vendored symlinks on Windows,
so the recipe skips the default extraction and unpacks the tarball with the msys
`tar` and `MSYS=winsymlinks:sys` in `prepare()`. `tools/make-dist.sh` refuses
to run on Windows; to package unreleased changes, generate the tarball from a
Linux or WSL2 checkout, or use the release asset.

Both packages install the launcher `direnv` into `/usr/bin`, the
implementation package into `/usr/lib/direnv/` (precompiled with
`python3 -m compileall` at package time, so the startup does not compile the
source on every run), the three libraries `stdlib.sh`, `stdlib_overlay.sh` and
`stdlib_posix.sh` into `/usr/share/direnv/`, the project tests into
`/usr/share/direnv/tests/`, and the man pages into `/usr/share/man/man1/`
(`direnv(1)`, `direnv-stdlib(1)`, `direnv-fetchurl(1)`).

Manual: copy `bin/direnv` somewhere in your `PATH` and keep `lib/direnv/`
as its sibling `../lib/direnv/` (the checkout layout); keep `stdlib.sh`,
`stdlib_overlay.sh` and `stdlib_posix.sh` one level above the package, or in
`/usr/share/direnv/`. The launcher's shebang is `/usr/bin/python3`, so the
manual layout needs the interpreter at that path.

The absolute shebang also selects the msys Python when the hook is evaluated
from UCRT64 or MINGW64, so the same `eval "$(direnv hook bash)"` works there
without an `MSYSTEM` guard. Building the package still belongs to the msys
environment.

After installing, wire the hook for your shell; see [Shell setup](#shell-setup):

```bash
# bash
eval "$(direnv hook bash)"
```

```python
# xonsh (~/.xonshrc)
execx($(direnv hook xonsh))
```

## Quick start

```bash
cd ~/myproject
echo 'export HELLO=world' > .envrc
direnv allow
# direnv: loading ~/myproject/.envrc
# direnv: export +HELLO
echo $HELLO
# world

cd ..
# direnv: unloading
```

Every time you modify an `.envrc` (or a `.env`), direnv requires you to run
`direnv allow` again before it executes it.

## Shell setup

### bash

Add to `~/.bashrc`:

```bash
eval "$(direnv hook bash)"
```

### fish

Add to your fish configuration (`~/.config/fish/config.fish`):

```fish
direnv hook fish | source
```

**Warning:** do *not* use `eval (direnv hook fish)`. Fish command substitution
splits the hook output into arguments and `eval` joins them with spaces, so
the comments inside the hook swallow the `end` that closes its `for` loops and
fish fails with `Missing end to balance this for loop`.

### xonsh

Add to `~/.xonshrc`:

```python
execx($(direnv hook xonsh))
```

The generated hook runs `direnv export json`, applies the diff to `XSH.env`
(`None` unsets the variable), and updates on every directory change
(`events.on_chdir`). It passes `XSH.env.detype()` to the subprocess because
xonsh does not sync `XSH.env` into `os.environ`, and that state
(`DIRENV_DIFF`, `DIRENV_WATCHES`, ...) is what keeps unload/reload working.

### Nushell

Nushell 0.104 or newer is supported without a dedicated `direnv hook nu`: the
clone emits the same `export json` document that the upstream hook consumes.
Add this to `config.nu`:

```nu
use std/config *

$env.config.hooks.env_change.PWD = $env.config.hooks.env_change.PWD? | default []

$env.config.hooks.env_change.PWD ++= [{||
  if (which direnv | is-empty) {
    return
  }

  direnv export json | from json | default {} | load-env
  # A changed PATH becomes a string; convert it back to a list.
  $env.PATH = do (env-conversions).path.from_string $env.PATH
}]
```

The hook runs on directory changes and applies the diff through `load-env`.
The snippet comes from upstream's `docs/hook.md`; there is no separate shell
adapter to install or configure in the clone.

### PowerShell

PowerShell 7.2 or newer is required. Add to your `$PROFILE`:

```powershell
Invoke-Expression "$(direnv hook pwsh)"
```

The hook runs `direnv export pwsh` on every directory change. Values are
emitted as PowerShell verbatim strings (only `'` is doubled), keys that
PowerShell cannot use in `${env:...}` are mapped to `\xHH`, and unsets use
`Remove-Item -LiteralPath`. The hook refuses to install on older versions.

### GitHub Actions

`direnv export gha` writes the `$GITHUB_ENV` heredoc format. Use it with a
run step such as `direnv export gha >> "$GITHUB_ENV"`; each value becomes a
`KEY<<ghadelimiter_...` block, so multi-line values reach the runner intact.
Removals are a no-op (the runner overwrites the environment file) and there
is no hook.

### Vim

`direnv export vim` prints Vim script (`call setenv(...)`) for the
[direnv.vim](https://github.com/direnv/direnv.vim) plugin, which is what
provides the hook. As upstream, a newline in a value is emitted as the
literal sequence `\n`, which Vim keeps verbatim.

### Murex

Add to your `~/.murex_profile`:

```sh
direnv hook murex -> source
```

The hook runs on every prompt (`event: onPrompt`) and applies
`direnv export murex`, a single JSON document.

### systemd

Not a shell but a target for `direnv export systemd`: the output is a
[systemd `EnvironmentFile`](https://0pointer.de/public/systemd-man/systemd.exec.html#EnvironmentFile=).
Removals are skipped (the format cannot unset). Note that upstream's
escaping of values that come single-quoted does not survive systemd's own
parser; the clone keeps the same bytes for parity (see `docs/BASELINE.md`).

### Other shells

Other shells (`zsh`, `tcsh`, `elvish`) have hooks generated by
`direnv hook <shell>`, mirroring the upstream templates.

## Supported commands

| Command | Description |
| --- | --- |
| `allow` (aliases: `permit`, `grant`) | Grant permission to load the given `.envrc` or `.env`. |
| `deny` (command name `block`, aliases: `deny`, `disallow`, `revoke`) | Revoke the authorization. |
| `export SHELL` | Load the `.envrc`/`.env` and print the diff as shell exports (`bash`, `zsh`, `json`, `gzenv`, `fish`, `elvish`, `tcsh`, `pwsh`, `gha`, `vim`, `murex`, `systemd`). |
| `hook SHELL` | Print the shell hook code. |
| `stdlib` | Print the stdlib available in the `.envrc` execution context. |
| `status` | Print debug status information (`--json` supported). |
| `reload` | Trigger an environment reload. |
| `exec DIR COMMAND` | Execute a command after loading the first `.envrc`/`.env` found in `DIR`. |
| `dotenv [SHELL] [PATH]` | Convert a `.env` file to export statements. |
| `watch`, `watch-dir`, `watch-list`, `watch-print` | Manage the list of watched files (not spawned during evaluation). |
| `current PATH` | Report whether direnv's view of a file is current (or stale). |
| `fetchurl URL [HASH]` | Fetch a URL into direnv's content-addressed storage. |
| `edit [PATH]` | Open the `.envrc` in `$EDITOR` and allow it afterwards. |
| `prune` | Remove old allowed and required files. |
| `log`, `version`, `help` | Utilities. |

Private commands used by the stdlibs (`dump`, `apply_dump`, `show_dump`,
`check-required`, ...) are also implemented; `direnv help --show_private`
lists them. A normal evaluation no longer calls `dump`: the shell writes its
environment to a file instead.

## Configuration

`direnv.toml` is read from `$XDG_CONFIG_HOME/direnv/direnv.toml` (or
`$DIRENV_CONFIG`). Supported keys include `log_format`, `log_filter`,
`strict_env`, `load_dotenv`, `hide_env_diff`, `disable_stdin`, `bash_path`,
`warn_timeout`, and a `whitelist` with `exact` and `prefix` entries. Authorized
files live in `$XDG_DATA_HOME/direnv/allow`, denials in `.../deny`, and
required-file approvals in `.../allowed-required`.

`whitelist.prefix` uses plain prefix matching, as upstream does: a prefix of
`/home/u/work` also authorizes `/home/u/workshop/.envrc`. Use `whitelist.exact`
or a prefix ending in `/` when that matters.

### Runtime selection

`DIRENV_RUNTIME=posix` selects the POSIX runtime; the default is `bash`.
`DIRENV_POSIX_SH` overrides the path to `dash` with any POSIX `sh` (for example
a BusyBox `sh` exposed through a symlink named `sh`). `direnv allow` records the
effective runtime and library identity, so changing `stdlib.sh`, the Bash
overlay or `stdlib_posix.sh` requires a new `direnv allow`.

## How it works

`direnv export SHELL` compares the current environment against the last known
state (`DIRENV_DIFF`, a gzenv-compressed JSON document) and prints the patch
for the requested shell. Loading an `.envrc` evaluates it through the selected
runtime:

```
# bash (default)
bash -c 'source <stdlib.sh> && source <stdlib_overlay.sh> && __main__ source_env <path>'

# posix
dash -c '. <stdlib_posix.sh> && __main__ source_env <path>'
```

The core creates two empty files in its cache directory and passes their paths
to the shell. `watch_file` appends paths to the watch file; `watch_dir` appends
a `D:`-marked path that the core expands recursively. At exit the shell writes
its exported variables to the dump file: NUL-delimited `KEY=VALUE` records from
`compgen -e` on Bash, an `export -p` listing on POSIX sh. The core parses both
formats in-process, so neither watches nor the dump start a `direnv`
subprocess. Environment keys that a shell cannot name are preserved from the
initial environment.

The state variables used are the same as upstream: `DIRENV_DIR`, `DIRENV_FILE`,
`DIRENV_WATCHES`, `DIRENV_DIFF`, `DIRENV_DUMP_FILE_PATH`, `DIRENV_REQUIRED`.

## Development

```bash
# Vendored upstream acceptance suite (tests unmodified)
tools/run-upstream-tests.sh          # required: stdlib + bash
tools/run-upstream-tests.sh all      # every suite whose shell is installed

# Project tests (from the source tree)
python -m unittest discover tests

# Project tests against the installed package
python -m unittest discover /usr/share/direnv/tests

# Formatting (development only; the runtime has no dependencies)
uv sync
uv run ruff format lib tests
uv run ruff format --check lib tests
```

`pyproject.toml` and `uv.lock` configure only the development environment; the
clone is not installed as a Python package and the version stays in
`lib/direnv/main.py`. Ruff excludes `tests/upstream`, which stays verbatim.

The upstream suite is a verbatim copy in `tests/upstream/test`; the runner
stages a temporary copy with the layout the upstream tests expect. The suite
deliberately triggers failure paths, so red `direnv: ...` lines are expected;
the runner confirms each suite with `== <suite>: passed ==`. To compare
against the real direnv, build it from the `upstream/` reference clone and run
`DIRENV_BIN=/path/to/direnv tools/run-upstream-tests.sh all` (see
`docs/BASELINE.md`).

`makepkg` runs the project tests and the required upstream suites in its
`check()` step, so `makepkg -f` (or `makepkg -si`) builds, tests, and installs
in one go. `docs/PLANNING.md` tracks pending work; `AGENTS.md` documents the
conventions for contributing and syncing the vendored tests on upstream
releases.

## License

MIT — see [LICENSE](LICENSE). The bundled `stdlib.sh` and the vendored
`tests/upstream/test` suite are direnv's own files, reused under their original
copyright and license notice.
