# ADR-0003: Modularize incrementally without changing behavior

The original 2795-line module was split into modules on the temporary `next`
branch, one extraction at a time. The public entry point is
`lib/direnv/main.py`, inside a flat `lib/direnv/` package; the launcher keeps
its absolute shebang and the installed paths stay `/usr/bin/direnv` and
`/usr/lib/direnv/`. The tarball and both PKGBUILDs now pack the package
directory instead of a single module. Every extraction had its own gate:
characterization tests, the full upstream acceptance suite and a benchmark
comparison against a frozen reference. The core reaches the evaluator through
a small runtime contract and remains free of shell syntax; the POSIX runtime
plan is deferred until this work is merged. `uv` and `pyproject.toml` are
development-only tooling, so runtime dependencies stay at zero. This does not
change the branch policy in ADR-0002: `next` is temporary, `main` stays the
only release line, and the upstream fix flow is unaffected.

## Considered Options

- **Big-bang rewrite of the module**: rejected; a single large change would make
  behavioral and performance regressions hard to attribute and would block the
  upstream fix flow for too long.
- **Keep the single module**: rejected; the concentration of unrelated
  responsibilities makes the code harder to navigate and test as it grows.
- **`src/` package layout with build backend and console scripts**: rejected;
  a generated console script would resolve Python from `PATH` and lose the
  absolute-shebang guarantee that MSYS2 needs. The flat package keeps the
  launcher and installed paths intact.
- **Add the POSIX runtime at the same time**: rejected; it combines a new
  evaluation backend with a structural refactor, so neither could be validated
  independently.
- **Eager facade that imports every module at startup**: rejected; issue #21
  already measured the startup cost of eager imports.

## Consequences

- Each extraction must leave the suite green and the benchmarks within the
  recorded targets before the next one starts.
- A measurable startup regression caused by the facade or the package layer is
  resolved by collapsing that layer, not by optimizing unrelated code.
- The runtime and shell contracts are documented early, so the POSIX runtime
  can be added later without changing the core.
- `uv` manages only the development environment; the PKGBUILDs install the
  package tree and precompile it with `compileall`, and the version stays in
  `lib/direnv/main.py`.
- New glossary terms (`Runtime`, `Shell adapter`) and the benchmark section in
  `../BASELINE.md` are part of the same change.
- `next` is deleted after validation; no release tags are cut on it.
