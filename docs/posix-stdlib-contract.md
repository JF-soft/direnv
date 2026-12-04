# POSIX stdlib compatibility contract

This document defines what it means, for the first POSIX slice, for the
clone-owned POSIX Stdlib to be equivalent to the upstream Stdlib. The two
libraries are separate implementations; only the observable behaviour below
is shared. See ADR-0004 for why they are separate.

## Supported subset

Both runtimes must produce the same variables and exit status for:

- `log_status`, `log_error`, `has`, `direnv_layout_dir`, `direnv_version`.
- `watch_file`, `watch_dir` and the resulting Watch list.
- `find_up`, `source_env`, `source_env_if_exists`, `source_up`,
  `source_up_if_exists`.
- `dotenv`, `dotenv_if_exists`, including values with spaces and quoting.
- `PATH_add`, `path_add`, `PATH_rm`, `path_rm`, `MANPATH_add` and
  `semver_search`.
- `env_vars_required` and `require_allowed`, including their diagnostics and
  exit status.
- `layout` and `direnv_layout_dir` (the CACHEDIR.TAG behaviour).
- Loading user extensions from `direnvrc` and `lib/*.sh` before the Envrc.

## Excluded helpers

`strict_env`, `unstrict_env`, `expand_path`, `join_args`, `PATH_rm`,
`fetchurl`, `source_url`, `use_*`, `on_git_branch`, `env_vars_required`,
`require_allowed`, `direnv_load`, `direnv_apply_dump` and the specific layout
helpers are **undefined** in the POSIX Stdlib. An Envrc that calls one fails
with a clear "not found" error. A silent no-op would not be compatible.

## Known limitations of the first slice

- Dotenv and watch scripts are emitted by the existing Bash export adapter.
  Values whose escaping needs Bash-only `$'...'` syntax are out of scope for
  the first slice; the contract scenarios use ordinary quoted values.
- `semver_search` uses `find -maxdepth`/`-mindepth`, which are widely
  available but not specified by POSIX. Utility portability is a separate
  phase; the contract is currently verified on Linux and MSYS2.
- `PATH_rm` matches entries with POSIX shell patterns in a `case` statement;
  upstream's extglob `+(...)` form is not part of this contract. `require_allowed`
  uses an internal POSIX serialization target for `check-required` diagnostics.
- POSIX mode uses `trap ... 0` rather than `trap ... EXIT`, and resolves the
  direnv executable from `DIRENV_EXE_PATH`. These are interpreter details,
  not part of the shared contract.
- Only Dash is certified. BusyBox Ash is deferred to the portability phase.

## Verification

The contract scenarios run from `python -m unittest discover tests`, once
with the Bash runtime and once with the POSIX runtime, and compare the same
observable values. `tools/posix-contract-check.sh` runs only that module for
diagnosis against a chosen `DIRENV_POSIX_SH`.
