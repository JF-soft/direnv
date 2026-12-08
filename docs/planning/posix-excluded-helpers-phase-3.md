# Phase 3 plan: remaining POSIX Stdlib helpers

Status: **future work, not started**. The decisions below were settled with the
user on 2026-12-07 and are locked. Implementation is meant to be delegated to
narrow, directed sub-agents, one ticket at a time, exactly as in
`docs/planning/posix-excluded-helpers-phase-2.md`.

## 1. Goal and scope

Move `on_git_branch` and the portable `use_*` helpers into the "Supported
subset" of `docs/posix-stdlib-contract.md`, with cross-runtime parity verified
by the contract suite.

In scope:

- `on_git_branch`.
- The dispatcher `use()`, and `use_vim`, `use_guix`, `use_julia`, `use_node`,
  `use_nodenv`.
- The prerequisites those helpers need: `load_prefix` and `layout_node`.

Explicitly out of scope, and **still undefined** in the POSIX Stdlib:

- `strict_env`, `unstrict_env`, `expand_path`, `join_args`.
- `use_nix`, `use_flake`, `use_flox`, `use_rbenv`.
- Every specific `layout_*` helper other than `layout_node` (including
  `layout_go`, `layout_python`, `layout_uv`, `layout_ruby`, etc.).

No change to the verbatim upstream `stdlib.sh`, to `tests/upstream/test`, or to
any Python command module. This phase is a POSIX Stdlib + contract-suite change.

## 2. Locked decisions

| # | Decision | Choice |
| --- | --- | --- |
| D1 | Scope | `on_git_branch` plus the portable `use_*` helpers listed above; the rest of group 1 stays excluded. |
| D2 | `on_git_branch -r` | Replace Bash `[[ $branch =~ $regex ]]` with POSIX `grep -Eq`. Document the divergence (POSIX ERE, one extra process, different invalid-regex handling). |
| D3 | `use_nix`, `use_flake`, `use_flox` | Remain excluded with their blockers documented. No speculative redesign with parallel lists or a new quoting channel. |
| D4 | Group 1 remnants | Remain excluded. A table-driven project test must assert a clear `not found` error for each one. |

## 3. Current state (after phase 2)

`stdlib_posix.sh` already supports: `log_status`, `log_error`, `has`,
`direnv_layout_dir`, `direnv_version`, `watch_file`, `watch_dir`, `find_up`,
`source_env`, `source_env_if_exists`, `source_up`, `source_up_if_exists`,
`dotenv`, `dotenv_if_exists`, `PATH_add`, `path_add`, `PATH_rm`, `path_rm`,
`MANPATH_add`, `semver_search`, `env_vars_required`, `require_allowed`,
`layout`, `fetchurl`, `source_url`, `direnv_apply_dump`, `direnv_load`, and
user extensions from `direnvrc`/`lib/*.sh`.

Useful pieces for this phase:

- `__direnv_absolute()` (`stdlib_posix.sh:34-45`) prefixes `$PWD` but does
  **not** normalize `.`/`..`/repeated slashes. Upstream `load_prefix()` uses
  the vendored `realpath.absolute()` (`stdlib.sh:201-227`), which does.
- `has()` uses POSIX `type`, so a shell function named `git`, `guix` or `julia`
  satisfies `has`.
- `direnv_load()` now works in POSIX and honours `DIRENV_DUMP_FILE_PATH`, which
  is what `use_guix`'s non-container branch relies on.
- `tests/test_posix_contract.py` has three reusable harness keys: `setup`
  (called as `scenario["setup"](project, base)` after static files are
  written), `path_prepend`, and `removed`. Ticket 1 adds one small fourth key,
  `not_watched`, to assert the absence of a Watch path.

The contract still lists `use_*`, `on_git_branch`, `strict_env`,
`unstrict_env`, `expand_path`, `join_args` and the specific layout helpers as
undefined. `test_excluded_helper_fails_clearly` currently uses `expand_path` as
its representative.

## 4. Undefined or unspecified upstream behaviour

This is the core risk register. "Undefined" means upstream itself leaves the
behaviour open (unbound parameters, externally generated shell text);
"unspecified" means upstream does not document an output format or ordering
that a POSIX port would otherwise have to guess. **Neither may be guessed by a
sub-agent.** Every entry below must be either reproduced explicitly in the
contract or recorded as a documented limitation.

| Helper | Upstream surface | Undefined / unspecified behaviour | Consequence for the POSIX contract |
| --- | --- | --- | --- |
| `on_git_branch` | `stdlib.sh:1607-1629`; PR #1648 / issue #1097 in `docs/upstream-triage.md:28` | With `set -u`, optional `$1` and `$2` are read unbound (`stdlib.sh:1615`, `:1625`). Upstream does not define what happens for a detached HEAD (`git branch --show-current` prints nothing), an invalid ERE, an empty pattern, or a regex containing `-`. `=~` semantics are Bash ERE with locale-dependent character classes. | Use `${1:-}`/`${2:-}` and define the result explicitly. Contract scenarios run without `set -u`, so the upstream bug is not exercised. D2 defines `grep -Eq -- "$pattern"` as the substitute. Detached HEAD, invalid ERE and empty-pattern behaviour are declared **out of scope** for this phase and must be recorded as limitations, not guessed. |
| `on_git_branch` | `stdlib.sh:1621` | Upstream watches `$git_dir/HEAD`, but only after the no-argument early return. With no branch argument there is **no watch**. `git rev-parse --absolute-git-dir` output for worktrees/submodules is git-version-dependent. | Contract must assert `watched_paths` for the named and `-r` cases, and assert **no** watch for the no-argument case. Mock `git` so the returned path is deterministic. |
| `use()` | `stdlib.sh:1218-1223` | No validation of `use_$cmd`; an unknown helper falls through to a shell "command not found" with status 127. The exact `log_status` text is not part of any test. | Preserve the dispatcher by name (`"use_$cmd" "$@"`), do **not** hardcode a whitelist: user-defined `use_foo` in `direnvrc` must keep working. Preserve exit status; do not invent diagnostics. |
| `use_julia` / `use_node` / `use_nodenv` | `stdlib.sh:1236-1268`, `:1318-1368`, `:1379-1394`; upstream tests `stdlib.bash:195-229` | `${JULIA_VERSION_PREFIX-julia-}` and `${NODE_VERSION_PREFIX-node-v}` use the **no-colon** default operator: an explicitly empty prefix stays empty. `$(<.nvmrc)` is a Bash shortcut. `NODE_VERSIONS`/`JULIA_VERSIONS` unset handling depends on `set -u`. The upstream `use_julia` test itself disables `set -u` (line 210). | POSIX port must keep `${VAR-default}` (NOT `${VAR:-default}`), use `$(cat .nvmrc)`, and set the version env vars explicitly in scenarios. Exact versions avoid the known `semver_search` prefix bug (#1666, `docs/upstream-triage.md:27`). |
| `use_julia` / `use_node` | `stdlib.sh:1259`, `:1356`, `:1267`, `:1364` | `[ -x ... ]` checks a real executable, so a shell-function mock is not enough. `julia --version` / `node --version` output is tool-defined, not direnv-defined. | `setup` must create real executable files with `chmod +x`; scenarios assert a captured `*_CHECK` variable rather than parsing log text. |
| `use_nodenv` | `stdlib.sh:1387` | `NODE_VERSIONS=... NODE_VERSION_PREFIX="" use_node ...` relies on assignments preceding a function call. Verified on 2026-12-07 that both `bash` and `dash` do not leak those assignments after the call. | Keep the same form; assert in a contract scenario that neither variable leaks into the final Diff. |
| `use_guix` | `stdlib.sh:1526-1558`; upstream test `stdlib.bash:231-257` | `guix shell --search-paths` and `guix time-machine ... --shell` output is shell code generated by Guix, not specified by direnv. The `--container` branch `eval`s it; the other branch calls `direnv_load guix ... --preserve=^DIRENV_DUMP_FILE_PATH$ -- "$direnv" dump`. The upstream test **mocks** `guix()` and `direnv_load()` as shell functions. | Contract scenarios must mock both as POSIX functions inside `.envrc` and emit POSIX-safe `export` statements. Do not run real `guix`. |
| `use_rbenv` | `stdlib.sh:1274-1278` | `rbenv init -` emits Bash-oriented shell code; `eval` under POSIX `sh` is undefined. | Excluded (D4). No approximation. |
| `use_nix` | `stdlib.sh:1403-1427` | Bash associative array `local -A values_to_restore` with `${!values_to_restore[@]}`: iteration order is unspecified. `join_args` output (`printf %q`) is defined only as "eval-able by bash". `nix-shell --run` output is tool-defined. Eight variables are restored/unset based on an `__UNSET__` sentinel. | Excluded (D3). A POSIX rewrite would need a new representation and a new quoting contract; upstream PR #1647 (`docs/upstream-triage.md:45`) may also add `require_allowed` in a later version sync. |
| `use_flake` | `stdlib.sh:1439-1449` | `nix print-dev-env` emits Bash code; `touch -h` is not POSIX; `nix profile wipe-history` has side effects outside the Diff. | Excluded (D3). |
| `use_flox` | `stdlib.sh:1472-1512` | Indexed arrays (`args+=`, `${#args[@]}`), `function name()` syntax, and `flox activate ... -c "$direnv dump"` output. | Excluded (D3). |
| `strict_env` / `unstrict_env` | `stdlib.sh:26-108`; `tests/upstream/test/strict_env_test.bash` | `__env_strictness` snapshots options with ``set +o | grep``, uses `((...))`, `local -i`, `eval "$old_shell_options"`, and `set -o pipefail`. `pipefail` and `SHELLOPTS`/`BASHOPTS` do not exist in POSIX `sh`. | Excluded (D4). `strict_env_test.bash` is Bash-only and cannot be reused. |
| `expand_path` | `stdlib.sh:184-227` | Vendored `realpaths` uses `[[ =~ ]]`, `BASH_REMATCH`, `shopt extglob`, `+(...)`, `(( ))` and `${@:2}`. Symlink and `..` semantics come from the vendored library, not from direnv. | Excluded (D4). Any implementation would need its own documented contract, not a port. |
| `join_args` | `stdlib.sh:169-171` | `printf '%q '` is a Bash extension; the serialized string is specified only as eval-able by Bash. | Excluded (D4). |
| `layout_*` (except `layout_node`) | `stdlib.sh:808-1217` | Many call external tools (`uv`, `opam`, `python`, `go`, `pipenv`, `pyenv`) and `eval` their output; several use arrays/`[[ ]]`. Upstream tests only `layout_uv` (`stdlib.bash:326-356`) and `layout_go` is not covered. | Only `layout_node` is in scope (D1). The rest stay excluded. |

General rule: `stdlib.sh` must stay verbatim. Upstream bugs and unspecified
formats are **not local fixes**; only a version sync can change them
(`docs/upstream-triage.md:27`, `:28`, `:34`, `:45`).

## 5. Blocker classification

| Class | Helpers | Exact blocker | Decision |
| --- | --- | --- | --- |
| Hard syntax blocker | `use_nix`, `use_flox` | Associative/indexed arrays, `function name()` | Excluded (D3) |
| Hard syntax blocker | `on_git_branch`, `strict_env`, `expand_path`, `join_args` | `=~`, `BASH_REMATCH`, `pipefail`, `%q`, extglob | `on_git_branch` solved by D2; others excluded |
| External-output blocker | `use_flake`, `use_rbenv`, `use_guix` (real tool), most `layout_*` | Tool emits Bash code; format unspecified by direnv | Mock in contract; real output remains out of scope |
| Verification gap | `on_git_branch`, `use_nix`, `use_flake`, `use_flox`, `use_rbenv`, most `layout_*` | No upstream test drives them | New contract scenarios only for in-scope helpers; excluded helpers get a clear-error test |
| Portable, no blocker | `use()`, `use_vim`, `use_guix` (mocked), `use_julia`, `use_node`, `use_nodenv`, `load_prefix`, `layout_node` | Only `[[ ]]`, `local`, `$(<file)`, `realpath.absolute` | In scope (D1) |

`on_git_branch` is the single helper whose hard blocker is solved by a
documented substitution rather than by exclusion. That substitution is a
deliberate, contract-visible divergence and must be recorded in the contract's
"Known limitations", together with the extra `grep -E` process on every
evaluation that uses `-r` (relevant on MSYS2, where process creation is slow).

## 6. Architecture and seams

There is one **seam**: the POSIX Stdlib function surface observed through
`direnv export json` in `tests/test_posix_contract.py`. No Python module, no
shell adapter and no core protocol changes. The `posix` adapter added in phase 2
is not involved.

Mocking strategy (Ticket 1 adds the single `not_watched` harness key):

- Where `has` and a command name suffice, define a POSIX shell function inside
  the scenario's `.envrc` (`git() { ...; }`, `guix() { ...; }`,
  `direnv_load() { ...; }`). Both runtimes support this.
- Where `[ -x PATH ]` requires a real file, use the existing `setup(project,
  base)` hook to write the executable into `project/` and `chmod +x`; the
  `.envrc` prepends `"$PWD/bin"` to `PATH`. `PATH` changes are part of the Diff
  but are asserted only with `contains`, never with `exact`.
- `path_prepend: [str(ROOT / "bin")]` remains necessary so `"$direnv"` resolves
  in both runtimes.

`load_prefix()` is the one new shared helper: it must be defined once in
`stdlib_posix.sh` and reused by `use_node`/`use_nodenv`. Its use of
`__direnv_absolute()` instead of upstream `realpath.absolute()` is a documented
limitation; contract scenarios must pass absolute prefixes.

## 7. Delegation tickets

Each ticket is self-contained. A sub-agent must stop and report if a decision
is not in this document. Every ticket ends with the per-ticket command list in
section 8.

### Ticket 1 — `on_git_branch` (no dependencies)

- **Goal**: `on_git_branch` in the supported subset, with D2's `grep -E`
  substitution.
- **Files allowed**: `stdlib_posix.sh`, `tests/test_posix_contract.py`.
- **Implementation**: POSIX translation of `stdlib.sh:1607-1629` using
  `__direnv_`-prefixed variables, `[ ]` instead of `[[ ]]`, `${1:-}`/`${2:-}`,
  `has git`, `git rev-parse --absolute-git-dir`, `watch_file "$git_dir/HEAD"`,
  `git branch --show-current`, and
  `printf '%s\n' "$branch" | grep -Eq -- "$pattern"` for `-r`. Keep the two
  exact `log_error` diagnostics. No `local`, no `exit`.
- **Harness**: add a `not_watched` scenario key that asserts each listed path
  is absent from `watch-print --null` output (the counterpart of
  `watched_paths`).
- **Scenarios** (mock `git` as a POSIX function returning a deterministic
  absolute `.git` path and branch `feature`; create `.git/HEAD` via `setup`):
  1. `on_git_branch_any` — no argument; assert success and
     `not_watched: [".git/HEAD"]`.
  2. `on_git_branch_named` — `on_git_branch feature`; assert success and
     `watched_paths: [".git/HEAD"]`.
  3. `on_git_branch_regex` — `on_git_branch -r '.*feature'`; assert success and
     the same watch.
  4. `on_git_branch_mismatch` — `on_git_branch other || export MISMATCH=1`;
     assert `MISMATCH=1`.
  5. `on_git_branch_missing_regex` — `on_git_branch -r`; `fails: True`,
     `stderr_contains` the missing-pattern diagnostic.
- **DoD**: all scenarios green under Bash, dash and BusyBox Ash; existing
  scenarios intact.
- **Out of scope for this ticket**: detached HEAD, invalid ERE and empty-pattern
  behaviour. Do not add scenarios or special cases for them; they are documented
  limitations in section 4.
- **Forbidden**: changing `runtime/channel.py`, `stdlib.sh`, upstream tests, or
  adding a Python regex helper.

### Ticket 2 — `use()`, `use_vim`, `use_guix`, `use_julia` (no functional
dependency; sequential by the delegation protocol)

- **Goal**: the dispatcher and the three portable helpers with upstream tests
  as reference.
- **Files allowed**: `stdlib_posix.sh`, `tests/test_posix_contract.py`.
- **Implementation**:
  - `use()` dispatches `"use_$cmd" "$@"`; no whitelist.
  - `use_vim()` uses `path_add DIRENV_EXTRA_VIMRC "${1:-.vimrc.local}"`.
  - `use_guix()` translates the `case` loop and the two branches; `__direnv_`
    variables replace `local`; `eval` remains `eval`.
  - `use_julia()` preserves `${JULIA_VERSION_PREFIX-julia-}` (no colon), uses
    `[ ]`, `semver_search`, `PATH_add`, `MANPATH_add`, and `julia --version`.
- **Scenarios**:
  1. `use_vim` — assert `DIRENV_EXTRA_VIMRC` contains `.vimrc.local`.
  2. `use_guix_search` — `setup` creates empty `guix.scm`, `manifest.scm` and
     `channels.scm` (they are watched unconditionally); mock `guix()` to print
     `export MODE=search`; call `use guix --container`; assert `MODE=search`.
  3. `use_guix_load` — same empty watched files; mock `direnv_load()` to
     `export MODE=load`; call `use guix --file=Config.scm`; assert `MODE=load`.
  4. `use_julia` — `.envrc` sets `JULIA_VERSIONS="$PWD/versions"`; `setup`
     writes `project/versions/julia-1.0.0/bin/julia` as an executable echoing
     `test-julia 1.0.0`; assert a captured `JULIA_CHECK` and that `PATH`
     contains `julia-1.0.0/bin`.
  5. `use_unknown` — `use no_such`; `fails: True`, assert `use_no_such` appears
     in stderr.
- **DoD**: green under both runtimes and BusyBox Ash; no real `guix`/`julia`
  executed.
- **Forbidden**: editing `commands/fetchurl.py`, upstream tests, or `stdlib.sh`.

### Ticket 3 — `load_prefix`, `layout_node`, `use_node`, `use_nodenv` (depends on
Ticket 2's `use()` dispatcher; sequential by the delegation protocol)

- **Goal**: the remaining portable `use_*` helpers and their prerequisites.
- **Files allowed**: `stdlib_posix.sh`, `tests/test_posix_contract.py`.
- **Implementation**:
  - `load_prefix()` uses `__direnv_absolute` plus the same seven
    `path_add`/`MANPATH_add`/`PATH_add` calls as `stdlib.sh:740-750`.
  - `layout_node()` is `PATH_add node_modules/.bin`.
  - `use_node()` uses `${NODE_VERSION_PREFIX-node-v}` (no colon),
    `$(cat .nvmrc)`, `[ ]`, `semver_search`, `load_prefix`, and
    `node --version`.
  - `use_nodenv()` uses `$(nodenv root)/versions`, `[ -e ]`, the
    assignment-prefixed `use_node` call, and `layout_node`.
- **Scenarios**:
  1. `load_prefix` — absolute prefix; assert `CPATH`, `LD_LIBRARY_PATH`,
     `LIBRARY_PATH`, `PATH`, `PKG_CONFIG_PATH` contain the prefix.
  2. `use_node` — `.envrc` sets `NODE_VERSIONS="$PWD/versions"`; `setup` writes
     `project/versions/node-v1.2.3/bin/node` as an executable and `.nvmrc`
     containing `v1.2.3`; assert a captured `NODE_CHECK` and that `PATH`
     contains `node-v1.2.3/bin`.
  3. `use_nodenv` — `setup` writes a `nodenv` mock whose `root` prints
     `$PWD/nodenv-root`, a fake `nodenv-root/versions/1.2.3/bin/node`, and
     `node_modules/.bin`; assert both bin directories are in `PATH`, and that
     `NODE_VERSIONS`/`NODE_VERSION_PREFIX` do not leak into the Diff.
- **DoD**: green under Bash, dash and BusyBox Ash.
- **Forbidden**: adding any other `layout_*` helper.

### Ticket 4 — Documentation, guardrails and validation (main agent)

- Update `docs/posix-stdlib-contract.md`: move the in-scope helpers into
  "Supported subset", remove them from "Excluded helpers", add D2's `grep -E`
  divergence, the `load_prefix` normalization limitation, the
  mocked-external-tool limitation, the detached-HEAD/invalid-ERE/empty-pattern
  limitations, and the no-guess rule for undefined upstream behaviour. Update
  the verification table and scenario count.
- Add a table-driven project test in `tests/test_posix_runtime.py` asserting a
  clear `not found` error for every remaining excluded helper: `strict_env`,
  `unstrict_env`, `expand_path`, `join_args`, `use_nix`, `use_flake`,
  `use_flox`, `use_rbenv`, and representative specific layouts
  (`layout_python`, `layout_uv`). Keep `test_excluded_helper_fails_clearly`.
- Add a "Later slices" note to ADR-0004 Consequences; add the phase to
  `docs/PLANNING.md` and `docs/planning/posix-runtime-action-plan.md`; set this
  document's status to implemented.
- Record the Runtime identity invalidation (re-authorization required) in the
  contract limitations.
- Run the full verification matrix and record results in section 11 below.

## 8. Verification matrix

| Command | Expected |
| --- | --- |
| `tools/posix-contract-check.sh` | all scenarios pass with Bash + dash |
| `DIRENV_POSIX_SH=/tmp/opencode/busybox-sh/sh tools/posix-contract-check.sh` | same scenarios pass with BusyBox `sh` |
| `python -m unittest discover tests` | whole project suite green |
| `tools/run-upstream-tests.sh` | stdlib + bash green, unmodified |
| `tools/run-upstream-tests.sh all` | every installed shell green |
| `python -m compileall -q lib tests` | clean |
| `uv run --frozen ruff check --select F,E9 <changed Python files>` | clean |
| `git diff --check` | clean |

Per-ticket command list (Tickets 1-3, in this order; report exact exit
statuses):

1. `python3 -m unittest tests.test_posix_contract -v` (repeatedly during TDD)
2. `tools/posix-contract-check.sh`
3. `DIRENV_POSIX_SH=/tmp/opencode/busybox-sh/sh tools/posix-contract-check.sh`
4. `python3 -m unittest discover tests`
5. `tools/run-upstream-tests.sh`
6. `python3 -m compileall -q lib tests`
7. `dash -n stdlib_posix.sh`
8. `uv run --frozen ruff check --select F,E9 tests/test_posix_contract.py`
9. `git diff --check`

Ticket 4 runs the whole matrix plus `tools/run-upstream-tests.sh all`. The
upstream `stdlib.bash` tests for `semver_search`, `use_julia`, `use_guix`,
`expand_path` and `layout_uv` are **read-only references**, never edited.

## 9. Delegation protocol

For each ticket the sub-agent receives: this document, the ticket section, the
exact list of files it may edit, the exact commands it must run, and the
definition of done. It must not:

- edit any file outside its ticket's list;
- change `stdlib.sh`, `tests/upstream/test`, `runtime/channel.py`, any Python
  command module, or the shell registry;
- make a design decision that is not locked in section 2;
- add dependencies, real external tools, network calls, stubs, or
  expected-failure markers;
- guess any behaviour listed in section 4.

It reports back: the diff summary, the red/green record per slice, the exact
commands run with their exit statuses, and any deviation or blocker. The main
agent reviews the diff, runs the wider suite, and only then opens the next
ticket. Tickets 1-3 are sequential: they all edit `stdlib_posix.sh` and
`tests/test_posix_contract.py`. Ticket 4 is not delegated.

## 10. Remain excluded (after this phase)

These stay **undefined** with a clear "not found" error; the list must replace
the current "Excluded helpers" paragraph in the contract:

`strict_env`, `unstrict_env`, `expand_path`, `join_args`, `use_nix`,
`use_flake`, `use_flox`, `use_rbenv`, and the specific `layout_*` helpers other
than `layout_node`. `on_git_branch`, `use()`, `use_vim`, `use_guix`,
`use_julia`, `use_node`, `use_nodenv`, `load_prefix` and `layout_node` are
supported (see "Supported subset").

A later version sync that adopts upstream PR #1647 (`require_allowed` for
`use_nix`/`use_flake`) or #1648 (`on_git_branch` under `set -u`) must be
reviewed against section 4 before any of these decisions are revisited.

## 11. Verification results (to be filled at implementation)

Status: not run. Ticket 4 must replace this paragraph with a dated table of
the exact commands from sections 8 and 9, their exit statuses, the project test
count, and the interpreters used (Dash and BusyBox Ash versions). Any deviation
from sections 1-4 must be recorded here too, as in phase 2 section 10.
