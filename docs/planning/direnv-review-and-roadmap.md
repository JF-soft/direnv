# Architecture improvement plan: incremental modularization

**Project:** [JF-soft/direnv](https://github.com/JF-soft/direnv)
**Status:** Accepted for work on the temporary `next` branch (2026-12-03)
**Supersedes:** the Spanish review document formerly at this path. This file is
the decision record and the work plan; all development artifacts are in English.
**Deferred:** `docs/planning/direnv-posix-runtime-implementation-plan.md` starts
only after this plan is complete and merged into `main`.

## 1. Purpose

Make the Python implementation maintainable by separating its responsibilities
into modules, without changing observable behavior, the upstream compatibility
contract, or the installed layout. The work happens on `next`, a temporary
integration branch: `main` stays the only release line and keeps receiving
upstream fix ports as described in ADR-0002.

This is an architectural change, not a feature change. Compatibility with
upstream direnv remains the primary contract, and Python remains the
implementation language because of the MSYS2 target and the Xonsh integration.

## 2. Current state (verified facts)

- `lib/direnv_mod.py` is 2795 lines and contains 24 commands, 14 shell classes,
  the dotenv parser, the state/diff machinery, authorization, watches,
  configuration and path helpers.
- `bin/direnv` is a 37-line launcher. It adds `lib/` (or the installed
  `/usr/lib/direnv`) to `sys.path` and imports `direnv_mod`, so Python reuses
  the precompiled bytecode (issue #22).
- `tools/make-dist.sh` validates `VERSION` in `lib/direnv_mod.py` against
  `pkgver` in `aur/PKGBUILD`, packs a fixed file list, and refreshes the
  `sha256sums` in both `aur/PKGBUILD` and `msys2/PKGBUILD`. The tool was a
  transitional way to check PKGBUILD compilation without publishing a GitHub
  release; it is not central to the project and stays as it is.
- Both PKGBUILDs install `lib/direnv_mod.py` to `/usr/lib/direnv/direnv_mod.py`
  and run `python3 -m compileall /usr/lib/direnv`.
- `BASELINE.md` records the accepted suites and the performance targets:
  < 250 ms for the common `cd` scenarios and < 1 s for a project load.
- `GLOSSARY.md` and `docs/adr/` already exist and are the authoritative domain
  vocabulary and decision log (ADR-0001, ADR-0002).

## 3. Fixed constraints

1. Preserve every observable interface: command names, state variables, export
   formats, hooks, authorization rules and exit codes.
2. Keep the upstream acceptance suite verbatim and green; never modify, skip or
   mark an upstream test as expected.
3. Keep the runtime based on Bash and the unmodified upstream `stdlib.sh`.
4. Keep the launcher, the source tarball file list, and both PKGBUILDs unchanged
   in this plan. A `src/` layout is explicitly out of scope.
5. Keep the runtime dependency-free (Python standard library only).
6. Keep startup cost under observation: no extraction is accepted on the basis
   of code structure alone.
7. Write all artifacts in English, including code comments, docs and ADRs.

## 4. Decisions

| ID | Decision | Choice | Reason |
| --- | --- | --- | --- |
| D1 | Module layout | Flat layout: public `lib/direnv_mod.py` plus internal `lib/direnv/` package | Matches mature Python CLIs such as Invoke; preserves launcher, tarball and PKGBUILDs |
| D2 | Public facade | `lib/direnv_mod.py` keeps `VERSION` and `main()`; `lib/direnv/__init__.py` uses lazy imports, never an eager facade | Issue #21 measured the cost of eager imports |
| D3 | Extraction order | Core, then runtime seam, then shell adapters, then commands/CLI | Each step has a smaller blast radius and a usable exit gate |
| D4 | Contracts | Small conceptual contracts; functions or `Protocol`, no mandatory inheritance; exact signatures deferred to implementation | Avoid premature abstraction |
| D5 | Runtime selection | No POSIX runtime and no automatic selection in this plan; the Bash runtime keeps its current semantics | POSIX work is a separate, later plan |
| D6 | Quality gate | Characterization tests plus full suite plus measured benchmarks at every extraction step | Prevent silent behavioral or performance regressions |
| D7 | Performance targets | Existing `BASELINE.md` targets are the gate; < 100 ms `cd` remains an aspiration | Do not invent a new threshold |
| D8 | Branch policy | `next` is temporary; `main` continues as the release line; periodic merges of `main` into `next` | Consistent with ADR-0002; no new ADR needed for the branch |
| D9 | Tooling | `uv` and `pyproject.toml` for development only; runtime stays stdlib-only | No build or install path changes; no version duplication |
| D10 | Domain docs | Add `Runtime` and `Shell adapter` to `GLOSSARY.md`; record D1–D4 in ADR-0003 | Terms and decisions are now settled |

## 5. Target module layout

The following layout is the target, not a schema to fill in. A module is
created only when a real responsibility needs it.

```text
bin/direnv             unchanged launcher
stdlib.sh              unchanged, verbatim upstream library
lib/
    direnv_mod.py      public entry point: VERSION, main(), lazy re-exports
    direnv/
        __init__.py    lazy facade, no eager imports
        core/
            __init__.py
            environment.py
            state.py
            diff.py
            authorization.py
            watches.py
            configuration.py
        runtime/
            __init__.py
            interface.py
            bash.py
        shells/
            __init__.py
            bash.py
            zsh.py
            fish.py
            xonsh.py
            elvish.py
            tcsh.py
            powershell.py
            murex.py
            gha.py
            vim.py
            systemd.py
            json.py
            gzenv.py
        commands/
            __init__.py
            export.py
            allow.py
            deny.py
            watch.py
            dotenv.py
            exec.py
            dotenv_parser.py
```

`direnv_mod.py` remains importable as a module and runnable as a script, so all
existing invocation paths keep working. `src/`, `pyproject.toml`-based builds,
setuptools entry points and changes to the release workflow are out of scope.

## 6. Internal contracts

### 6.1 Core

The core owns **Configuration file** discovery, **Authorization**, **Watch**
registration, **State**, **Diff** computation and **Export** preparation. It is
independent of the evaluation runtime and of the interactive shell. It neither
generates shell syntax nor reads shell-specific quoting rules. Dependencies are
explicit rather than implicit global state.

### 6.2 Runtime

The **Runtime** contract covers the real evaluation flow. A runtime adapter
defines its identifier, executable and arguments, how the matching standard
library is loaded, its input environment and data, how it evaluates the
**Configuration file**, how the resulting environment is captured, how
diagnostics and exit codes are reported, and its working-directory behavior.

The Bash adapter wraps the current behavior behind this contract without
changing it. The core invokes the selected runtime through the contract only.
In this plan there is one runtime, so selection logic stays trivial and no
fallback is introduced. The contract is written down now so the deferred POSIX
plan can add a second backend without touching the core.

### 6.3 Shell adapters

A **Shell adapter** generates the **Hook** and the **Export** for one
interactive shell, including assignment, removal, quoting and escaping syntax,
and shell-specific events such as Xonsh's `on_chdir`. The core produces the
**Diff**; adapters translate it. The contract is expressed as module functions
or a `Protocol`; inheritance is optional. The conceptual operations are
`generate_hook()` and `export_environment()`, with exact signatures decided at
implementation time.

## 7. Phases and exit gates

Every phase ends with its own gate. A failed gate means the step is reduced or
reverted before the next one starts.

### Phase 0 - Freeze the reference

- Run the full acceptance suite, project tests and benchmarks on every
  available platform.
- Record the environment, the 20-run min/median/max values and the import-time
  profile in the "Modularization (next branch)" section of `BASELINE.md`.
- Add characterization tests for behavior that will be moved in phase 1.

**Gate:** reference recorded; all suites green before any code moves.

### Phase 1 - Extract the core

- Move environment handling, state, diff, watches and path/hash/XDG
  resolution into `lib/direnv/core/`.
- Keep `Config`, `RC` and `find_rc` in the entry point for now: they call
  `bash_escape` and `stdlib_file`, so moving them before the runtime seam
  would make the core depend on Bash details. They move in phase 2.
- Re-export through the lazy facade; keep every external interface identical.
- Add unit tests where coverage is missing.

**Gate:** per-step characterization tests, full suite, benchmarks and import
profile compared with the frozen reference.

### Phase 2 - Add the runtime seam

- Define the runtime contract and adapt the existing Bash evaluation behind it.
- Move `Config`, `RC` and `find_rc` into the core once the runtime seam owns
  `stdlib.sh` lookup and Bash escaping.
- Keep the same `stdlib.sh`, the same environment protocol and the same error
  handling. Do not add runtime selection or the POSIX runtime.

**Gate:** full suite green; the core reaches the evaluator only through the
runtime contract.

### Phase 3 - Extract shell adapters

- Move hook generation, export formatting and quoting rules into
  `lib/direnv/shells/`, one module per shell.
- Preserve each shell's existing formats, including JSON, gzenv and the Xonsh
  hook. Check no shell syntax remains in the core.

**Gate:** each available shell suite green; export formats byte-compatible with
the frozen reference.

### Phase 4 - Separate commands and CLI

- Move command implementations into `lib/direnv/commands/`; reduce the
  dispatcher to argument parsing, selection, error translation and exit codes.
- Load only the modules a command needs; keep `direnv version` cheap.

**Gate:** all 24 commands and their aliases still dispatch correctly; startup
and export benchmarks within the frozen targets.

### Phase 5 - Validate and merge

- Run the full suite on every available platform, including the MSYS2 `msys`
  environment where it can run.
- Fill in the before/after benchmark table in `BASELINE.md` and compare with
  the < 250 ms and < 1 s targets.
- Merge `next` into `main` and delete the branch. Only after this does the
  POSIX runtime plan start.

**Gate:** all suites green on all available platforms, no unexplained
performance regression, and the decision to merge recorded in `BASELINE.md`.

## 8. Testing strategy

| Level | Purpose | Home |
| --- | --- | --- |
| Unit | Isolated core, runtime and adapter behavior | `tests/` (stdlib `unittest`) |
| Integration | Interaction between core, runtime and adapters | `tests/` |
| Acceptance | Upstream compatibility | `tests/upstream/test`, via `tools/run-upstream-tests.sh` |
| Platform | Linux and MSYS2 differences | existing suites on each platform |
| Performance | Startup and critical paths | `tools/benchmark.sh`, `python3 -X importtime` |

Characterization tests accompany every extracted module. An upstream failure
is reported and fixed in the clone, never excluded or marked expected.

## 9. Performance method

- Freeze a reference before phase 1 with `tools/benchmark.sh` and
  `python3 -X importtime`; the latter is the standard way to attribute import
  cost to a module.
- Keep the existing method: 20 runs per measurement, min/median/max in
  milliseconds, no discarded runs, the same checkout and Python per series.
  Record the scenarios as A, B, C, D, D2 and E, as defined by
  `tools/benchmark.sh`.
- Compare each phase against the frozen reference on the same machine. The
  gate is the existing `BASELINE.md` target: < 250 ms for A, D, D2 and E, and
  < 1 s for B. The < 100 ms aspiration in the old review is not a gate.
- If the facade or package layer adds a measurable cost that breaks the gate,
  collapse that layer rather than micro-optimize elsewhere. Do not optimize
  without a measurement.

## 10. Development tooling

- `pyproject.toml` and `uv.lock` live at the repository root for development
  commands (`uv sync`, `uv run`) and tool configuration only.
- The version stays in `lib/direnv_mod.py`; `pyproject.toml` does not duplicate
  the literal. `tools/make-dist.sh` keeps its current version check.
- Runtime dependencies remain zero. `unittest` from the standard library is
  preferred for tests; extra development dependencies are declared only where
  no standard-library equivalent exists.
- Neither `pyproject.toml` nor `uv.lock` is added to the source tarball. The
  PKGBUILDs do not gain `uv` as a dependency and their `check()` functions keep
  using `python3 -m unittest` and `bash tools/run-upstream-tests.sh`.

## 11. Out of scope

- The POSIX runtime and `posix-stdlib.sh` (deferred plan).
- A `src/` layout, a build backend, console-script entry points or any change
  to the launcher, tarball, PKGBUILDs and release workflow.
- Changes to observable behavior, upstream tests or the verbatim `stdlib.sh`.
- A Python parser or interpreter for `.envrc`.
- New features, or turning the clone into a general environment manager.
- Rewriting `tools/make-dist.sh`, including the suggested `make-sdist.sh`
  idea; it can be handled as a separate ticket after this plan.

## 12. Definition of done

- [ ] The public layout, launcher, tarball and PKGBUILDs are unchanged.
- [ ] The core is independent of runtime and shell syntax.
- [ ] The Bash runtime is behind the documented runtime contract.
- [ ] Each interactive shell has its own adapter; Xonsh uses its own events.
- [ ] The CLI dispatches commands without importing unused modules.
- [ ] `GLOSSARY.md`, ADR-0003 and the `BASELINE.md` section are in English.
- [ ] All suites are green on every available platform.
- [ ] Before/after benchmarks are recorded and meet the existing targets.
- [ ] `next` is merged into `main` and deleted; the POSIX plan can then start.

## 13. References

- `GLOSSARY.md`: domain vocabulary, including `Runtime` and `Shell adapter`.
- `docs/adr/0001-agent-skills-configuration.md`: issue tracker and domain docs.
- `docs/adr/0002-integration-workflow.md`: branch and release policy.
- `docs/adr/0003-incremental-modularization.md`: this plan's architecture ADR.
- `BASELINE.md`, section "Modularization (next branch)": reference and results.
- `docs/issues-benchmarks.md`: benchmark design record.
- `docs/planning/direnv-posix-runtime-implementation-plan.md`: deferred plan.
