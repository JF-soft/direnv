# Phase 2 plan: move four excluded helpers into the POSIX contract

Status: **implemented on 2026-12-07**. The decisions below were settled with
the user and locked, then implemented by three directed sub-agents, one ticket
at a time, with the main agent running the final checks. See section 9 for the
single deviation from the original ticket boundaries.

## 1. Goal and scope

Move `direnv_apply_dump`, `direnv_load`, `fetchurl` and `source_url` from the
"Excluded helpers" section of `docs/posix-stdlib-contract.md` into the
"Supported subset", with cross-runtime parity verified by the contract suite.

Explicitly **out of scope**: `expand_path`, `join_args`, `strict_env`,
`unstrict_env`, `use_*`, `on_git_branch`, the specific `layout_*` helpers, and
any change to the verbatim upstream `stdlib.sh` or the vendored upstream tests.
Group 1 of the earlier analysis stays undefined; this plan covers only the
helpers that are implementable without changing observable upstream semantics.

## 2. Locked decisions

| # | Decision | Choice |
| --- | --- | --- |
| D1 | `apply_dump` interface | Optional `[SHELL]` argument: `direnv apply_dump <FILE> [SHELL]`. Default target is `bash`, preserving every existing one-argument call; the new target is the hidden `posix` adapter. |
| D2 | `direnv_load` | Mirror the upstream flow in POSIX syntax (`stdlib.sh:537-583`): `mktemp`, `DIRENV_DUMP_FILE_PATH`, a child that runs `direnv dump`, `apply_dump ... posix`, `.`, and `DIRENV_WATCHES` restoration. No change to `runtime/channel.py`. |
| D3 | `source_url` security | Parity with the tracked `stdlib.sh` (v2.38.2): validate URL and integrity hash, `log_status`, `fetchurl`, then `. "$path"`. No `require_allowed`. |
| D4 | Scope | Only the four helpers above; group 1 remains excluded. |

## 3. Invariants (hard constraints for every ticket)

- `stdlib.sh` and `tests/upstream/test` stay byte-identical. No test is skipped,
  modified or marked expected-failure.
- No stubs or silent no-ops: an unsupported helper must still fail clearly.
- No external dependencies; no network access in tests (use `file://` URLs).
- All artifacts in English. Small changes; the full suite runs after each one.
- Never evaluate an `.envrc` without prior authorization.
- Hidden commands stay hidden. `apply_dump` with one argument must keep behaving
  exactly as upstream (Bash output).
- Changing `stdlib_posix.sh` changes the POSIX Runtime identity and invalidates
  existing POSIX authorizations. This is expected and must be documented, not
  worked around.
- The contract must pass with both `dash` and BusyBox `sh` (`DIRENV_POSIX_SH`).

## 4. Architecture: seams, not scattered edits

The design keeps a small interface over a large amount of behaviour, so each
ticket changes one place.

### 4.1 The serialization seam (D1)

`Shell.export()` (`lib/direnv/shells/base.py`) is the **seam**. It already has
two **adapters**: `BashShell` and `PosixShell` (`shlex.quote`-based, hidden from
the public shell list). `cmd_apply_dump` (`lib/direnv/commands/state.py:55-66`)
currently hardcodes `get_shell("bash")`, which makes the second adapter
hypothetical for this command. Generalizing it to `detect_shell(target)` with a
`bash` default makes the seam real: one **module**, one interface, two adapters,
and both runtimes get the behaviour without a parallel command. This is the
**leverage** of the change; `dotenv posix` and `check-required posix` already
cross the same seam and prove the pattern.

Interface invariants: `FILE` remains the first argument; `[SHELL]` defaults to
`bash`; an unknown target raises the same `unknown target shell '<x>'` error as
`dotenv`; the command stays hidden. `main.py` help text must say `[SHELL]`.

### 4.2 `cmd_dump` is untouched (D2)

`cmd_dump` (`state.py:28-52`) already accepts `[SHELL] [FILE]` and already reads
`DIRENV_DUMP_FILE_PATH` from the child environment. The default `gzenv` target is
what `stdlib.sh` uses. Therefore `direnv_load` is a **consumer** of the
serialization seam, not a new protocol. `runtime/channel.py` and the file-based
watch/dump protocol stay unchanged.

### 4.3 The command wrappers (D3)

`direnv fetchurl` is already a Python command (`commands/fetchurl.py`) with no
Bash involvement. `fetchurl()` is a one-line wrapper; `source_url()` is a POSIX
translation of `stdlib.sh:511-526`. No new Python module is needed.

### 4.4 Contract wording

`docs/posix-stdlib-contract.md` currently says evaluation "neither ... starts
`direnv watch`, `direnv watch-dir` or `direnv dump` as a subprocess". After this
phase the wording must distinguish **core evaluation** from an Envrc that
explicitly calls `direnv_load`: the core still uses the file channel, while
`direnv_load` deliberately starts a child that writes a `direnv dump` file. The
existing `test_evaluation_does_not_spawn_watch_or_dump_commands` uses a plain
Envrc and must stay green unchanged.

## 5. Delegation tickets

Each ticket is self-contained: exact files, exact behaviour, exact tests, exact
definition of done. A sub-agent must not redesign anything; if a decision is not
in this document it must stop and report, not improvise.

### Ticket 1 — Target-driven `apply_dump` (no dependencies)

- **Goal**: `direnv apply_dump <FILE> [SHELL]` emits POSIX-safe statements for
  the `posix` target and unchanged Bash statements by default.
- **Files allowed**: `lib/direnv/commands/state.py`, `lib/direnv/main.py`
  (help text only), one new `tests/test_apply_dump_posix.py`.
- **Changes**:
  1. In `cmd_apply_dump`, accept a second optional argument (`len(args) > 3`
     is the `too many arguments` error), resolve it with `detect_shell`, and
     default to `get_shell("bash")`. Keep the diff computation and
     `gzenv_unmarshal` unchanged.
  2. Update the `apply_dump` `Command` usage list from `["FILE"]` to
     `["FILE", "[SHELL]"]`.
  3. New tests (reuse the launcher resolution from `tests/test_direnv.py`):
     generate a gzenv dump with `direnv dump`, run
     `apply_dump FILE` and `apply_dump FILE posix`, `eval` each output under the
     matching interpreter, and assert a value with spaces, a multi-line value
     and an unset variable survive. Assert the one-argument form still emits
     Bash `$'...'` syntax for a value containing a newline, and that an unknown
     target raises `unknown target shell '<x>'`.
- **DoD**: new tests pass; `python -m unittest discover tests` passes; the
  upstream `stdlib.bash` `direnv_apply_dump` test still passes.
- **Forbidden**: touching `stdlib_posix.sh`, `stdlib.sh`, upstream tests, or the
  shell registry.

### Ticket 2 — `direnv_apply_dump` and `direnv_load` in POSIX (depends on 1)

- **Goal**: both helpers become part of the supported subset.
- **Files allowed**: `stdlib_posix.sh`, `tests/test_posix_contract.py`,
  `tests/test_posix_runtime.py`.
- **Changes**:
  1. Add `direnv_apply_dump()` calling `"$direnv" apply_dump "$1" posix` and
     `eval`-ing the output (POSIX `eval`).
  2. Add `direnv_load()` as the POSIX translation of `stdlib.sh:537-583`:
     `mktemp -dt direnv.XXXXXX`, `DIRENV_DUMP_FILE_PATH="$output_file" "$@"`,
     `test -s`, `"$direnv" apply_dump "$output_file" posix >"$script_file"`,
     `. "$script_file"`, `rm -rf`, restore `DIRENV_WATCHES` when wiped, restore
     the previous `DIRENV_DUMP_FILE_PATH`, and `return` the captured exit code.
     Replace `[[ ... ]]` with `[ ... ]`; use `test -n`/`test -z` for the watch
     and path restores. Do **not** call `exit`: the existing `trap ... 0` owns
     the dump-at-exit behaviour.
  3. Extend the contract harness in `tests/test_posix_contract.py` with an
     optional `"setup"` hook called after the static `files` are written, and an
     optional `"path_prepend"` scenario key so a child `bash -c '... direnv dump'`
     can resolve the launcher. Add these scenarios:
     - `direnv_apply_dump`: `FOO=bar direnv dump > env.dump` then
       `direnv_apply_dump env.dump` and `export RESULT=$FOO`.
     - `direnv_load_child_env`: `direnv_load bash -c 'export CHILD=1; unset REMOVE_ME; direnv dump'`,
       with `REMOVE_ME` supplied through `extra_env`; assert `CHILD`, `REMOVE_ME`
       removal and `AFTER`.
     - `direnv_load_restores_watches`: `watch_file extra.txt` plus a child that
       unsets `DIRENV_WATCHES`; assert the watched path survives.
  4. Keep `test_excluded_helper_fails_clearly` using `expand_path` (still group
     1); do not delete it.
- **DoD**: `tools/posix-contract-check.sh` passes, including with
  `DIRENV_POSIX_SH` pointing at BusyBox `sh`; project suite passes.
- **Forbidden**: changing `runtime/channel.py`, `cmd_dump`, `stdlib.sh`, or
  upstream tests.

### Ticket 3 — `fetchurl` and `source_url` (depends on 2's harness)

- **Goal**: both helpers become part of the supported subset, with no network
  in the test suite.
- **Files allowed**: `stdlib_posix.sh`, `tests/test_posix_contract.py`.
- **Changes**:
  1. `fetchurl()` = `"$direnv" fetchurl "$@"` (POSIX-valid as-is).
  2. `source_url()` = POSIX translation of `stdlib.sh:511-526`: `[ -z "$url" ]`,
     `[ -z "$integrity_hash" ]`, `log_status`, `fetchurl`, `. "$path"`, and the
     same two `log_error` diagnostics. No `require_allowed` (D3).
  3. Use the `"setup"` hook added to the contract harness in Ticket 2 to create
     a local fixture and compute its
     `sha256-<base64>` integrity string per temp directory. Scenarios:
     - `fetchurl`: `file://` URL, assert the returned CAS path and its content.
     - `source_url`: `file://` URL with integrity, source a POSIX-safe script,
       assert `FETCHED` and `AFTER`.
     - `source_url_missing_args`: `fails: True`, assert the missing-argument
       diagnostics in `stderr`.
- **DoD**: contract passes on dash and BusyBox `sh`; project suite passes;
  no test performs a real network request.
- **Forbidden**: changing `commands/fetchurl.py` (keep the upstream SHA-384/512
  and no-timeout behaviour), fixing upstream bugs, touching `stdlib.sh`.

### Ticket 4 — Documentation and final validation (main agent, not delegated)

- Update `docs/posix-stdlib-contract.md`: move the four helpers into "Supported
  subset", remove them from "Excluded helpers", add the D2/D4 wording and the
  new known limitations (non-shell identifier keys in `apply_dump posix`,
  `source_url` content must be POSIX, `fetchurl` inherits upstream limits).
- Add a short "Later slices" note to ADR-0004 Consequences; add the phase to
  `docs/PLANNING.md` and `docs/planning/posix-runtime-action-plan.md`.
- Record the Runtime identity invalidation (re-authorization required) in the
  contract limitations.
- Run the full verification matrix and record results.

## 6. Verification matrix

| Command | Expected |
| --- | --- |
| `tools/posix-contract-check.sh` | all scenarios pass with Bash + dash |
| `DIRENV_POSIX_SH=/tmp/busybox-sh/sh tools/posix-contract-check.sh` | same scenarios pass with BusyBox `sh` |
| `python -m unittest discover tests` | whole project suite green |
| `tools/run-upstream-tests.sh` | stdlib + bash green, unmodified |
| `tools/run-upstream-tests.sh all` | every installed shell green |
| `git diff --check` | clean |

Ticketing rule: each of Tickets 1-3 ends with at least the contract runner and
the project suite; Ticket 4 runs the whole matrix.

## 7. Risks and mitigations

- **Non-shell identifier keys**: `PosixShell.export()` uses `shlex.quote(key)`,
  but `export 'ProgramFiles(x86)'=...` is not valid POSIX. This stays a
  documented limitation in `docs/posix-stdlib-contract.md`: POSIX sh cannot
  name such a key, so it cannot appear as a changed value in a shell-produced
  dump. The existing `non_shell_identifier_key` contract scenario asserts the
  core preservation path; a general fix belongs to a separate ticket.
- **`mktemp -d`** is a widely available utility, not POSIX-specified. Already
  covered by the contract's "utility portability is a separate phase" note; keep
  it because upstream uses it and both certified platforms provide it.
- **`DIRENV_WATCHES` restoration** must be tested explicitly; the core writes
  one final Watch list after parsing the dump file, so losing the variable
  inside `direnv_load` would silently drop watches.
- **`source_url` content**: the helper can only source POSIX-compatible
  snippets. Bash-only fetched content remains out of scope and must be
  documented, not silently accepted.
- **`fetchurl` upstream limits**: SHA-384/512 names never match the SHA-256 CAS
  lookup and the request has no timeout. These are parity decisions
  (`docs/upstream-triage.md`), not local fixes.

## 8. Delegation protocol

For each ticket the sub-agent receives: this document, the ticket section, the
exact list of files it may edit, the exact commands it must run, and the
definition of done. It must not:

- edit any file outside its ticket's list;
- change `stdlib.sh`, `tests/upstream/test`, `runtime/channel.py`, or
  `commands/fetchurl.py`;
- make a design decision that is not locked in section 2;
- add dependencies, network calls, stubs, or expected-failure markers.

It reports back: the diff summary, the exact commands run, their exit statuses,
and any deviation or blocker. The main agent reviews the diff, runs the wider
suite, and only then opens the next ticket. Tickets 1, 2 and 3 are sequential:
2 and 3 both edit `stdlib_posix.sh` and `tests/test_posix_contract.py`, so they
must not run in parallel. Ticket 4 runs the full matrix.

## 9. Deviation from the ticket boundaries

Ticket 3's `file://` fixture design was blocked by a pre-existing clone bug in
`cmd_fetchurl` (`lib/direnv/commands/fetchurl.py`): it used
`getattr(response, "status", 200)`, but `urllib` returns an `addinfourl` with
`.status = None` for `file://` and `data:` URLs. Both runtimes failed, so the
no-network test design could not work. The sub-agent stopped and reported
instead of improvising, as required.

The main agent applied the minimum prerequisite fix: treat a missing HTTP
status as success and only reject an explicit non-200 status. HTTP behaviour
and the upstream SHA-384/512 and no-timeout limits are unchanged. This was the
only file touched outside the three implementation tickets' allowed lists; the
sub-agent then completed Slices 1-3 without further deviations. All contract
scenarios pass under Bash, dash and BusyBox Ash, and the project suite is at
101 tests.

## 10. Verification results (2026-12-07)

Recorded after the final commit, on Linux with Python 3.14.10 and Dash 0.5.13.4:

| Command | Result |
| --- | --- |
| `python -m unittest discover tests` | 101 tests, OK |
| `DIRENV_POSIX_SH=/tmp/opencode/busybox-sh/sh python -m unittest discover tests` | 101 tests, OK |
| `tools/posix-contract-check.sh` | OK (Bash + dash) |
| `DIRENV_POSIX_SH=/tmp/opencode/busybox-sh/sh tools/posix-contract-check.sh` | OK (Bash + BusyBox Ash 1.36.1-4) |
| `tools/run-upstream-tests.sh` | stdlib + bash passed |
| `tools/run-upstream-tests.sh all` | all installed suites passed (bash, zsh, fish, elv, tcsh, ps1, mx) |
| `python -m compileall -q lib tests` | OK |
| `uv run --frozen ruff check --select F,E9 <changed Python files>` | All checks passed |
| `git diff --check c08a8aa HEAD` | clean |
