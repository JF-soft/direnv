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
- `fetchurl` and `source_url`; fetched content must be POSIX-compatible.
- `direnv_apply_dump` and `direnv_load` through the POSIX `apply_dump` target.
- `layout` and `direnv_layout_dir` (the CACHEDIR.TAG behaviour).
- Loading user extensions from `direnvrc` and `lib/*.sh` before the Envrc.

## Excluded helpers

`strict_env`, `unstrict_env`, `expand_path`, `join_args`, `use_*`,
`on_git_branch` and the specific layout helpers are **undefined** in the
POSIX Stdlib. An Envrc that calls one fails with a clear "not found" error.
A silent no-op would not be compatible. `PATH_rm`/`path_rm`,
`env_vars_required`, `require_allowed`, `fetchurl`, `source_url`,
`direnv_apply_dump` and `direnv_load` are supported (see "Supported subset").

## File-based evaluation protocol

Both runtimes evaluate an authorized Envrc with a file channel provided by the
core. The core creates two empty files in its cache directory and passes their
paths to the evaluating shell as `DIRENV_WATCH_FILE` and `DIRENV_DUMP_FILE`.
These are internal channel inputs: they are not part of the Diff and are not
exported to the hook.

- **Watch file.** `watch_file` appends each path as a NUL-delimited record.
  `watch_dir` appends a record prefixed with `D:`; the core expands that
  directory recursively and registers every file and directory beneath it.
  Neither helper starts a `direnv` process. The core writes one final Watch
  list after ingesting the file; no legacy watch protocol is merged.
- **Dump file.** At exit the Bash runtime writes NUL-delimited `KEY=VALUE`
  records with `compgen -e` and `printf`; the POSIX runtime writes the
  `export -p` listing. The core parses both encodings in-process and does not
  start a `direnv dump` process. The encoding is an internal choice of the
  Runtime and is not part of this contract.
- **Observable result.** For the same Envrc, both runtimes produce the same
  variables, Watch list and exit status. Diagnostics go to stderr in both.
  Core evaluation neither imports `tempfile`/`shutil` nor starts `direnv watch`,
  `direnv watch-dir` or `direnv dump` as a subprocess. An Envrc that explicitly
  calls `direnv_load` does start its own child that writes a dump, as upstream
  does; that is not a core evaluation step.

## Known limitations of the first slice

- A key that is not a valid shell identifier (for example `ProgramFiles(x86)`)
  cannot be represented by `export -p`. It is not changed by an Envrc, so the
  core preserves it from the initial environment instead of dropping it. A
  value containing NUL cannot be represented in the Bash watch or dump records.
- Changing the Bash overlay or the POSIX Stdlib changes the Runtime identity
  recorded in the Authorization. An Authorization from one Runtime is not
  valid for the other; legacy allow files without an identity remain Bash-only.

- Dotenv and watch scripts are emitted by the existing Bash export adapter.
  Values whose escaping needs Bash-only `$'...'` syntax are out of scope for
  the first slice; the contract scenarios use ordinary quoted values.
- `apply_dump posix` emits `export`/`unset` statements through the POSIX
  adapter, which quotes with `shlex.quote`. A key that is not a valid shell
  identifier cannot be represented there either; the core still preserves such
  keys from the initial environment.
- `source_url` can only evaluate POSIX-compatible fetched content; a fetched
  Bash-only snippet is out of scope. It does not require `require_allowed`,
  matching the tracked upstream release.
- The clone's `fetchurl` treats a missing HTTP status as success so local
  `file://` URLs can be tested without network; an explicit non-200 HTTP status
  is still rejected. The upstream SHA-384/512 and no-timeout limits below are
  unchanged.
- `semver_search` uses `find -maxdepth`/`-mindepth` and `direnv_load` uses
  `mktemp`; both are widely available but not specified by POSIX. Utility
  portability is a separate phase; the contract is verified on Linux and MSYS2.
- `PATH_rm` matches entries with POSIX shell patterns in a `case` statement;
  upstream's extglob `+(...)` form is not part of this contract. `require_allowed`
  uses an internal POSIX serialization target for `check-required` diagnostics.
- POSIX mode uses `trap ... 0` rather than `trap ... EXIT`, and resolves the
  direnv executable from `DIRENV_EXE_PATH`. These are interpreter details,
  not part of the shared contract.
- Dash is the default interpreter. BusyBox Ash has also been verified (see the
  table below); other POSIX shells remain outside the verified set.

## Limits shared with upstream

These observable limits are kept for parity with the tracked upstream release;
they are candidates to report upstream, not local fixes (see
`upstream-triage.md`):

- `whitelist.prefix` uses plain prefix matching, so a prefix without a trailing
  `/` also authorizes a **Configuration file** in a sibling directory that
  shares the prefix.
- **Watch** freshness has one-second granularity: two edits to a watched file
  in the same second do not trigger **Reload**. **Authorization** is unaffected
  because it uses content hashes.
- `fetchurl` accepts SHA-384/SHA-512 integrity strings but always hashes with
  SHA-256, so the **Content-addressed storage** lookup never matches those
  names; its URL request has no timeout.

## Verification

The contract scenarios run from `python -m unittest discover tests`, once
with the Bash runtime and once with the POSIX runtime, and compare the same
observable values. Alongside the supported-subset cases they cover multi-line
values, keys that are not shell identifiers, recursive directory watches,
`apply_dump`/`direnv_load` (including Watch restoration), and `fetchurl`/
`source_url` with `file://` fixtures and computed SRI hashes. Project tests
also assert the Runtime identity changes caused by the overlay and by the POSIX
Stdlib. `tools/posix-contract-check.sh` runs only that module for diagnosis.

The tests honor `DIRENV_POSIX_SH`: set it to an absolute path to run the same
contract against another POSIX `sh`; without the variable they default to
`dash`. The runtime invokes a single executable as `[path, "-c", ...]`, so a
multi-call binary such as BusyBox has to be exposed through a symlink named
`sh`:

```bash
mkdir -p /tmp/busybox-sh
ln -s /usr/bin/busybox /tmp/busybox-sh/sh
DIRENV_POSIX_SH=/tmp/busybox-sh/sh tools/posix-contract-check.sh
```

| POSIX `sh` | Version | Result |
| --- | --- | --- |
| dash | 0.5.13.4 | default; all 101 project tests and the contract pass (2026-12-07) |
| BusyBox `sh` | 1.36.1-4 | contract and all 101 project tests pass (re-verified 2026-12-07) |
