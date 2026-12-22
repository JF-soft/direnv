# Design review: optional dotenvx support for direnv (clone extension)

**Status:** proposal under review. No implementation, no locked decisions.

This file is the realistic adaptation of the original Spanish draft. It keeps
the useful idea — delegate decryption to the external `dotenvx` CLI and reuse
direnv's environment lifecycle — but replaces the generic provider architecture
with the seams this repository actually has, and records the constraints and
open decisions that the original draft did not cover. Development artifacts in
this repository are written in English (`AGENTS.md`).

**Objective (restated):** let an authorized `.envrc` load values from a
dotenvx-readable `.env` file (plain or encrypted) into the shell environment,
using direnv's normal load/unload lifecycle, with `dotenvx` as an optional
user-installed CLI and no non-stdlib Python dependency.

## 1. Where this fits in the project

- The acceptance criterion is the vendored upstream suite run unmodified
  (`tests/upstream/test`, `tools/run-upstream-tests.sh`). Upstream direnv
  v2.38.2 has no dotenvx support (no occurrences in `upstream/`), so this is a
  **clone-only extension**, not a compatibility port. `stdlib.sh` stays
  verbatim; no upstream test is modified, skipped or marked as expected.
- The clone must keep using the Python standard library only. `dotenvx` is an
  external executable resolved through `PATH`, installed by whoever wants the
  feature. No Node, npm or Go dependency is added to `aur/PKGBUILD`,
  `msys2/PKGBUILD` or `tools/make-dist.sh`.
- The only legitimate seam for a new `.envrc` helper is a clone-owned library:
  `stdlib_overlay.sh` (loaded after the verbatim `stdlib.sh` in the Bash
  runtime) and `stdlib_posix.sh` (POSIX runtime). See
  `docs/adr/0005-runtime-driven-serialization.md` and
  `docs/adr/0004-posix-runtime-and-stdlib.md` for why `stdlib.sh` itself cannot
  be touched.
- This does not change the tracked upstream version, so `VERSION` and `pkgver`
  stay as they are. If the extension is ever released it is a clone-only change
  and bumps `pkgrel` in both PKGBUILDs together.

## 2. Review findings on the original draft

| # | Finding | Evidence | Consequence for the design |
| --- | --- | --- | --- |
| 1 | The `EnvironmentProvider` Protocol, `LoadContext` and `providers/` tree (§5) describe a framework this code does not have. | The real pattern is `stdlib.sh:230-250` → `$direnv dotenv bash` → `lib/direnv/commands/dotenv.py` → `shell.export()` → `eval`. | Drop the plugin framework and `typing` (removed from the startup path in #21). One function returning `Mapping[str, str]` behind a private command is enough. |
| 2 | Changing the overlay was treated as an ordinary code change. | `lib/direnv/runtime/bash.py:129-141`, `lib/direnv/runtime/posix.py:26-34`, `docs/posix-stdlib-contract.md:66-68`. | Adding a helper changes the **runtime identity** recorded in authorizations. All existing `.envrc`/`.env` authorizations need `direnv allow` again. Announce it; it is intended behavior, not a regression. |
| 3 | The draft talks about shells (Bash/Fish/Xonsh) but not about the **two evaluation runtimes**. | `DIRENV_RUNTIME=posix`, `stdlib_posix.sh:145-178` has its own `dotenv`. | Decide whether the helper also goes into the POSIX Stdlib and the Compatibility contract, or stays Bash-only. |
| 4 | Shell serialization was described as a separate concern to be verified per shell. | `lib/direnv/shells/registry.py:12-27` (13 targets), `lib/direnv/shells/base.py:45-46`. | Reusing `shell.export()` gives every target for free; the private command should accept `[SHELL]` exactly like `direnv dotenv`. |
| 5 | The `.env`-as-RC case was ignored, although objective 2 is about `.env` files. | `lib/direnv/core/paths.py:69-72` (`load_dotenv`), `lib/direnv/runtime/bash.py:157` and `runtime/posix.py:51` (`fn = "dotenv"`). | With `load_dotenv = true` and no `.envrc`, an encrypted `.env` becomes the RC and is parsed by the plain parser: ciphertext is silently exported as a value. Rule this out explicitly or define a separate path. |
| 6 | Watch registration was assumed to happen "somewhere in direnv". | `stdlib.sh:242`, `stdlib_posix.sh:152-154`, `lib/direnv/runtime/channel.py:59-82`. | Watches drive reload. The helper must register the env file and, where possible, the key source. |
| 7 | Key custody was assumed to be `.env.keys` (§8: "no leer `.env.keys` desde Python"). | dotenvx docs: `.env.keys` beside the env file by default; since December 2026 the OS keychain is the default and `.env.keys` is the CI fallback; 1Password, Bitwarden and Armor are also providers. | Only file-based keys can be watched. Key rotation through a keychain or remote provider cannot trigger a reload; document the limit, do not promise it. |
| 8 | The exact CLI flags were left to verify. | `docs/cli/get.md`, `CHANGELOG.md` 1.25.0 and 2.7.0. | `--quiet` is global (before `get`); `--format=json` with **no KEY** returns a JSON object; `--file` belongs to `get`; `--strict` (since 1.25.0) makes a missing file or decryption failure exit 1; an inherited variable normally wins unless `--overload`; `--all` would inject the whole machine environment; `--mask` (2.7.0) is opt-in. Pin a minimum version and fix the invocation. |
| 9 | "No secrets in logs / no persistent cache" was considered sufficient. | `lib/direnv/core/environment.py:37-44,124-126`: `DIRENV_DIFF` is JSON + zlib + base64 of **previous and next values**; `commands/status.py:61-67` prints watch paths; `commands/export.py:92-107` prints variable **names** only. | `DIRENV_DIFF` is compressed, **not encrypted**, and lives in the shell environment while loaded (visible to child processes). direnv is not a secret store once values are decrypted. `hide_env_diff` only suppresses the status names. |
| 10 | Input validation was invented from scratch. | `DumpFormat.NUL`, `read_export_dump`, `preserve_non_shell_keys` in `lib/direnv/runtime/dump.py`; `docs/posix-stdlib-contract.md:62-76`. | A value containing NUL cannot be represented in the Bash dump; keys that are not shell identifiers are preserved, not exported. Validate against the backend's real limits. |
| 11 | Typed errors and a "configurable timeout" had no counterpart in the code. | `main.py:406-425` prints `direnv: error …` for `DirenvError`; `core/configuration.py:86-92,177-181` (`warn_timeout`, `parse_duration`). | Use `DirenvError` subclasses and follow the existing option pattern; no logging framework. |
| 12 | A shell function named `dotenvx` shadows the CLI of the same name. | The helper is a shell function in the evaluation context; the CLI is a separate process started from Python. | Calls such as `dotenvx get …` inside `.envrc` would hit the helper instead of the CLI. Name collision is an open decision. |

## 3. Architecture: the real seam

```
.envrc (authorized)
  -> BashRuntime.load / PosixRuntime.load
  -> stdlib.sh + stdlib_overlay.sh   (or stdlib_posix.sh)
  -> helper dotenvx [FILE]           (watch_file, log_error)
  -> "$direnv" dotenvx <SHELL> [FILE]        (private command)
  -> subprocess: dotenvx --quiet get --strict --format=json --file <ABS_PATH>
  -> JSON object -> Mapping[str, str] -> shell.export() -> eval in evaluator
  -> EvaluationChannel dump -> build_env_diff -> shell hook applies the diff
```

There is no second tracking mechanism: the values appear as ordinary variables
set during `.envrc` evaluation and are removed/restored by the existing diff on
unload. New Python code belongs in `lib/direnv/commands/` (already shipped by
`tools/make-dist.sh:75`), plus one private `Command` and one `_ACTION_MODULES`
entry in `lib/direnv/main.py`, mirroring `dotenv` (private, no `Config`).

The child process must receive the **evaluation environment** (`env` passed to
the command), not a raw `os.environ`, so that `DOTENV_PRIVATE_KEY*`,
`DOTENV_FILE` and expansion of `$VAR` behave in the context of the `.envrc`.
`cwd` should be the project/file directory, as `cmd_dotenv` sets `PWD` to the
file's directory (`lib/direnv/commands/dotenv.py:25-26`).

## 4. Candidate shape (to be confirmed, not decided)

- `lib/direnv/commands/dotenvx.py`: `cmd_dotenvx(env, args)` with the same
  argument handling as `cmd_dotenv` (`detect_shell`, default `.env`, absolute
  path), then `subprocess.run([...], shell=False, stdout=PIPE, stderr=PIPE,
  text=True, check=False, timeout=…)`, strict JSON validation, and
  `print(shell.export(values))`. Typed errors subclass `DirenvError`.
- `stdlib_overlay.sh`: `dotenvx()` mirroring `dotenv()` in `stdlib.sh:234-250` —
  resolve the path, `watch_file` it, `log_error` if missing, then
  `eval "$("$direnv" dotenvx bash "$@")"`; additionally watch a file-based key
  source when present.
- `stdlib_posix.sh`: the equivalent helper using `dotenvx posix`, only if POSIX
  parity is chosen (and then add it to `docs/posix-stdlib-contract.md`).
- `lib/direnv/main.py`: private `Command("dotenvx", …)` + `_ACTION_MODULES`.
- `tests/`: unit tests with a stub executable, and an optional integration test
  that runs only when a real `dotenvx` is installed. `tests/upstream/test` stays
  untouched.

Verified invocation:

```text
dotenvx --quiet get --strict --format=json --file <ABSOLUTE_PATH>
```

with `--overload` only if D1 chooses parity with `dotenv`. Never `--all`,
`--mask`, `--pretty-print`, `--format=eval*` or a KEY argument (a KEY changes
the output from a JSON object to a scalar or subset).

## 5. Verified dotenvx facts

| Fact | Source |
| --- | --- |
| `--format=json` is the default; `get` with no key returns a JSON object. | <https://dotenvx.com/docs/cli/get/#json-output> |
| `--quiet` is a global option (`dotenvx --quiet get …`); `--file`/`-f` is a `get` option. | <https://dotenvx.com/docs/cli/get/#--quiet--q>, <https://dotenvx.com/docs/cli/get/#--file--f> |
| `--strict` (1.25.0, 2024-11-25) exits 1 on a missing file or decryption failure. | `dotenvx/CHANGELOG.md` 1.25.0 |
| Inherited environment normally wins; `--overload` prefers the file. | <https://dotenvx.com/docs/cli/get/#--overload--o> |
| `--all` includes machine environment variables; `--mask` (2.7.0) is opt-in. | <https://dotenvx.com/docs/cli/get/#--all--a>, `CHANGELOG.md` 2.7.0 |
| `.env.keys` beside the env file is the default key file; deploy keys come from `DOTENV_PRIVATE_KEY*` and `DOTENV_FILE`. | <https://dotenvx.com/docs/deploy/>, <https://dotenvx.com/docs/cli/get/#--keys-file--fk> |
| OS keychain is now the default key custody, `.env.keys` the CI fallback. | <https://dotenvx.com/changelog/> (December 2026) |
| Windows install via `winget install dotenvx`; 3.0 release candidate is a Rust binary. | <https://dotenvx.com/changelog/> (November 2026) |

The docs change over time: Phase 0 below must fix a minimum version and verify
these flags against that actual build.

## 6. Open decisions (explicitly not decided)

| # | Decision | Options and evidence needed |
| --- | --- | --- |
| D1 | Precedence with inherited variables | `--overload` (parity with `dotenv`, whose `eval export` overrides) vs dotenvx default (inherited value wins). Needs a decision on whether `dotenvx` should behave like `dotenv`. |
| D2 | Runtime parity | Bash overlay only, or Bash + POSIX Stdlib + Compatibility contract + contract scenarios. The latter costs more but keeps one observable contract. |
| D3 | Helper name | `dotenvx` (explicit, matches the CLI, but shadows it inside `.envrc`) vs a distinct name such as `dotenvx_load`. |
| D4 | Timeout configuration | `DIRENV_WARN_TIMEOUT`-like environment variable, a `direnv.toml` option, or a fixed default; must use `parse_duration` and keep startup lazy. |
| D5 | Minimum dotenvx version | 1.25.0 is the floor for `--strict`; modern `--file` spelling and the 3.x binary may justify a higher floor. Verify against one installed build. |
| D6 | `load_dotenv = true` conflict | Document "an encrypted `.env` requires an `.envrc`" (helper-based) vs a separate RC path for encrypted files. Auto-detecting ciphertext is out of scope (per the original draft). |
| D7 | Key-source watches | Watch `.env.keys` when it exists (file-based custody only) and document that keychain/remote rotation needs `direnv reload` or a manual `cd`. |
| D8 | POSIX path conversion under MSYS2 | `dotenvx` is a native Windows binary there; verify that a POSIX `--file` path survives argument conversion from the msys Python before claiming MSYS2 support. |

## 7. Consequences and limits to document

- **Re-authorization.** Changing the overlay (or the POSIX Stdlib) changes the
  runtime identity; existing authorizations become invalid and need
  `direnv allow` again. This is a deliberate safety property (ADR-0005, #61).
- **State is not a secret store.** Decrypted values are present in the exported
  environment and, compressed but not encrypted, in `DIRENV_DIFF`; they are
  visible to child processes and through `direnv dump`/`show_dump`. No persistent
  cache of decrypted values, no secrets in logs, messages, argv or temp files.
- **Diagnostics.** `stderr` from dotenvx may include paths, key names or error
  codes (`[MISSING_ENV_FILE]`); filter it before showing it. Never log stdout,
  the mapping, or the full environment. `log_status` only prints variable names.
- **Failure must be loud.** A CLI failure, timeout, invalid JSON or unexpected
  structure ends the evaluation with a non-zero status; no partial environment.
  `BashRuntime.load` / `PosixRuntime.load` turn a non-zero evaluation into a
  `DirenvError` (`main.py:406-425` prints `direnv: error …`).
- **Watch freshness** has one-second granularity (shared upstream limit in the
  Compatibility contract).
- **Performance.** On MSYS2 process creation is expensive; `dotenvx` runs only
  when an authorized `.envrc` is evaluated (load/reload), never on the
  no-`.envrc` fast path. A timeout prevents a hung provider from blocking the
  prompt.
- **Packaging.** `lib/direnv` and the overlay already ship in the deterministic
  tarball (`tools/make-dist.sh:75`); no new packaging step is needed.

## 8. Realistic phased plan with verification gates

**Phase 0 — verify the external CLI, no repository changes.** Install one
pinned dotenvx build in an isolated directory (outside this repository),
confirm the exact flags, the JSON shape for plain and encrypted values, the
exit status with `--strict`, precedence with an inherited variable, and the
MSYS2 POSIX-path behavior (D5, D8). Record version and sample outputs.

**Phase 1 — private command.** Add `cmd_dotenvx` and its `main.py` entry, with
unit tests using a stub executable for: success, missing executable, timeout,
non-zero exit, invalid JSON, wrong types, invalid keys/values, and shell
serialization (spaces, quotes, multiline, UTF-8, empty values) through
`shell.export()`. Gates: `python -m unittest discover tests` and
`tools/run-upstream-tests.sh`.

**Phase 2 — helper and lifecycle.** Add `dotenvx()` to `stdlib_overlay.sh`,
including `watch_file` of the env file and the file-based key source, plus
project tests for load, reload, unload/restore and failure propagation. Gates:
`tools/run-upstream-tests.sh all`, `python -m unittest discover tests`, and a
manual `direnv allow` / `cd` round trip (including the expected
re-authorization). No upstream test changes.

**Phase 3 — parity and docs (only if D2 chooses it).** Add the POSIX helper and
contract scenarios, then document the optional dependency, the example
`.envrc`, key delivery in development/CI, common errors and the security limits
in `README.md`, `man/direnv.1` and `docs/PLANNING.md` (English). Gates:
`tools/posix-contract-check.sh`, both suites, and an installed-package check.

No `VERSION`/`pkgver` bump at any phase; `pkgrel` only if released, in both
PKGBUILDs together.

## 9. Acceptance criteria (verifiable)

- The vendored upstream suite stays byte-identical and green; `dotenv` behavior
  is unchanged.
- Without `dotenvx` installed, direnv behaves exactly as before; using the
  helper produces a clear error naming the file and the cause.
- With the stub (and optionally a real CLI), values from both plain and
  dotenvx-readable encrypted files become shell variables through the existing
  diff, and are restored on unload.
- A load failure yields a non-zero evaluation and no partial environment.
- No new Python dependency and no cryptographic or key-management code in the
  clone; the provider only returns a mapping.
- The same provider path serves every shell target through `shell.export()`.

## 10. Out of scope

Cryptography, key generation/rotation/distribution, becoming a secret manager,
changing `.env` or `.envrc` formats, automatic ciphertext detection, dotenvx's
`--all`, `--mask`, `--convention`, multiple files, `--keys-file` or Armor
options, `.env` as an RC under `load_dotenv`, watching OS keychains or remote
providers, caching decrypted values, and claiming MSYS2/Windows support before
Phase 0 verifies it.

## 11. References

- Internal: `AGENTS.md`, `docs/PLANNING.md`, `docs/posix-stdlib-contract.md`,
  `docs/adr/0004-posix-runtime-and-stdlib.md`,
  `docs/adr/0005-runtime-driven-serialization.md`,
  `tests/upstream/README.md`, `tools/run-upstream-tests.sh`,
  `tools/make-dist.sh`.
- dotenvx: <https://dotenvx.com/docs/cli/get/>,
  <https://dotenvx.com/docs/deploy/>,
  <https://dotenvx.com/docs/custody/keyring/>,
  <https://dotenvx.com/changelog/>,
  <https://github.com/dotenvx/dotenvx/blob/main/CHANGELOG.md>.
