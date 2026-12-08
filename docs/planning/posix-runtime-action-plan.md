# POSIX runtime: agreed action plan

This is the working plan for the POSIX runtime, derived from the design tree
settled on 2026-12-04. The longer design document is
`docs/planning/direnv-posix-runtime-implementation-plan.md`; the architectural
decision is `docs/adr/0004-posix-runtime-and-stdlib.md`.

## Settled decisions

- Dash is the interpreter of the new **POSIX runtime**. It is not a new
  **Shell adapter**: the interactive adapters are unchanged.
- `stdlib.sh` stays verbatim from upstream. `stdlib_posix.sh` is clone-owned;
  the two libraries share only a documented **Compatibility contract**.
- The first version certified Dash only. BusyBox Ash was verified later
  (1.36.1-4, 2026-12-06; see `../posix-stdlib-contract.md`); other POSIX shells
  remain outside the verified set.
- The interpreter path is explicit via `DIRENV_POSIX_SH`, defaulting to
  `dash` on `PATH`. An unavailable interpreter is an error; there is no
  fallback to Bash.
- The first `stdlib_posix.sh` subset is: `log_status`, `log_error`, `has`,
  `watch_file`, `watch_dir`, `find_up`, `source_up`, `source_up_if_exists`,
  `source_env`, `source_env_if_exists`, `dotenv`, `dotenv_if_exists`,
  `PATH_add`, `path_add`, `MANPATH_add`, `direnv_layout_dir`, `layout`,
  `direnv_version`, `semver_search`. `PATH_rm`, `path_rm`,
  `env_vars_required` and `require_allowed` were added later and are part of
  the current contract (see `../posix-stdlib-contract.md`).
- Bash-specific helpers (`strict_env`, `unstrict_env`, `expand_path`,
  `join_args`, `use_*`, `on_git_branch`, specific layouts) are excluded, not
  stubbed. An Envrc using one fails with a clear error; that failure is part
  of the contract. `fetchurl`, `source_url`, `direnv_load` and
  `direnv_apply_dump` were excluded in the first slice and added later in
  `posix-excluded-helpers-phase-2.md`.
- Environment capture was initially planned as `direnv dump json "" >&3`
  from a POSIX `__main__`; ADR-0005 replaced it with the shared file channel,
  so no `direnv dump` subprocess is started during evaluation.
- The POSIX library version (hash of `stdlib_posix.sh`) is part of the
  **Authorization** identity: changing it requires re-approval.
- The contract suite runs from `python -m unittest discover tests` and has a
  direct runner for diagnosis against Dash.
- `stdlib_posix.sh` ships in the source tarball and the installed layout from
  the first slice.

## Vertical slices

1. **POSIX runtime evaluates a bare Envrc** — blocked by: none. Adds
   `PosixRuntime` and a minimal `stdlib_posix.sh` containing only the POSIX
   `__main__`; `DIRENV_RUNTIME=posix` selects it and `DIRENV_POSIX_SH`
   resolves Dash. Deliverable: `direnv allow` plus `direnv export bash`
   round-trips an Envrc that only sets variables, with no fallback and a
   clear error when Dash is missing.

2. **First `stdlib_posix.sh` subset** — blocked by: 1. Implements the agreed
   subset in POSIX syntax and loads it from `__main__`. Deliverable: an Envrc
   can watch files, source other env files, parse dotenv and extend `PATH`
   under Dash; excluded helpers fail clearly.

3. **Compatibility contract and cross-runtime suite** — blocked by: 2.
   Writes `docs/posix-stdlib-contract.md` and a `tests/posix/` suite that runs
   the same scenarios with Bash and Dash, comparing variables, **Watch list**
   and exit status. Deliverable: the suite runs from `unittest discover` and
   from a direct runner.

4. **Packaging, identity and documentation** — blocked by: 2. Ships
   `stdlib_posix.sh` in both PKGBUILDs and the tarball, uses its hash as the
   POSIX `library_version`, and records validation in `../BASELINE.md`. ADR-0004
   and the glossary entries are already in place.

5. **Release** — blocked by: 1, 2, 3, 4. Bumps `pkgrel`, refreshes checksums,
   merges into `main` and tags. No POSIX release is attempted before the
   contract suite is green.

## Explicitly out of scope for this round

- Certification of POSIX shells other than Dash and BusyBox Ash, and
  cross-platform portability.
- Replacing Bash as the default runtime.
- Parsing Bash syntax or interpreting Bash-only Envrc files under POSIX.
- Adding or changing interactive shell adapters.
- Changes to the verbatim `stdlib.sh` or to vendored upstream tests.
