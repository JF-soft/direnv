# ADR-0004: POSIX runtime with a separate Dash stdlib

The POSIX runtime evaluates Envrc files with Dash, not Bash, and uses a clone-owned `stdlib_posix.sh` instead of the verbatim upstream `stdlib.sh`. The two libraries share only a documented compatibility contract; the first version certifies Dash alone, admits a small subset of helpers, and leaves Bash-specific helpers undefined so an Envrc that uses them fails clearly. This keeps the upstream library untouched and makes divergence explicit instead of hiding it behind placeholders.

## Considered Options

- **Port `stdlib.sh` in place under POSIX sh**: rejected; its helpers rely on `shopt`, arrays, `[[ ]]`, `printf %q` and `BASH_REMATCH`, so a mechanical port would change semantics without a contract to test against.
- **One shared library for both runtimes**: rejected; `stdlib.sh` must stay verbatim per AGENTS.md, and a shared file would couple the two runtimes' evolution.
- **Certify Dash and BusyBox Ash at once**: rejected; Ash is deferred to the portability phase so the first slice has one interpreter to verify.
- **Stub or no-op the Bash-specific helpers**: rejected; a silent no-op would make an Envrc look successful while producing different variables.

## Consequences

- Changing `stdlib_posix.sh` changes the POSIX runtime identity and invalidates POSIX authorizations.
- An Envrc that uses an excluded helper fails with a clear error; this is part of the compatibility contract, not a defect.
- Dash must be available for POSIX mode; the interpreter path is explicit (`DIRENV_POSIX_SH`) with no fallback to Bash.
- BusyBox Ash 1.36.1-4 was verified later (2026-12-06) with the same contract suite; see `../posix-stdlib-contract.md`.
- A later slice added `fetchurl`, `source_url`, `direnv_apply_dump` and `direnv_load` to the POSIX Stdlib through the POSIX `apply_dump` adapter; the group 1 helpers remain undefined. See `../planning/posix-excluded-helpers-phase-2.md`.
