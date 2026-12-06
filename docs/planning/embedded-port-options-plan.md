# Plan: embedded port options (C and Zig)

## Status

Future work, not started. No issue, no branch and no change to the Python clone
or to any release. This file records the two options and the decision criteria
so the choice can be made later with the context intact.

## Motivation

The clone is Python standard-library only and evaluates `.envrc` through an
external shell. On 2026-12-06 the POSIX runtime was validated with BusyBox
1.36.1 `sh` as well as dash (see `docs/BASELINE.md`, "POSIX shell portability"):
most embedded Linux systems run BusyBox and many can install Python, so the
current clone already works there. The remaining gap is Python itself — roughly
8 ms of interpreter start on Omarchy plus its memory footprint — on systems
where Python is absent or too heavy.

A native port would remove that dependency without changing the observable
behaviour. Two implementation languages are under consideration:

- **C**, for embedded systems in general.
- **Zig**, for the targets supported by Zig's cross compiler.

## Use cases and scope

The "`cd` activates the environment" model belongs to an interactive terminal
with a shell that can hook `cd`. It does not apply uniformly to embedded targets:

| Context | Activation | Implication for the port |
| --- | --- | --- |
| Interactive login shell (bash, zsh, fish) | the existing hook runs on `cd` | no change; the port must emit the same hook output |
| BusyBox `sh` / ash | no hook exists: `direnv hook sh` is an unknown target and the `posix` adapter is internal-only | automatic activation would need a new `cd` wrapper, which upstream does not have and would break parity |
| Service / appliance (no interactive user) | `direnv exec <dir> <cmd>` or `export` from an init script | hooks are irrelevant; the port can be smaller and needs no shell integration |

If the goal is services, hooks can be dropped from the first port. If the goal
is BusyBox terminals, the activation mechanism is a design task of its own and
should be decided before coding.

This also changes the value of the port: on embedded targets the ~8 ms Python
interpreter start matters more than on a desktop, while switching dash for
BusyBox `sh` gives no measurable gain (see `docs/BASELINE.md`).

## Shared specification

Both options are a reimplementation of the host program, not a launcher around
`bin/direnv`. The `.envrc` itself should keep being evaluated by an external
POSIX sh (`bash` or BusyBox `sh`), reusing the same Stdlib: reimplementing shell
evaluation inside the native binary would be a much larger project and would
break parity.

Both must reproduce:

- the CLI surface (`hook`, `export`, `allow`/`deny`, `status`, `reload`, `exec`,
  `dotenv`, `watch`, `fetchurl`, `expand_path`, `stdlib`, `version`, ...);
- the state protocol (`DIRENV_DIR`, `DIRENV_FILE`, `DIRENV_DIFF`,
  `DIRENV_WATCHES`, `DIRENV_REQUIRED`) and the gzenv format (JSON + zlib +
  base64url);
- authorization by content hash, including `allowed-required` files;
- the file-based watch/dump channel from ADR-0005;
- the export formats and hooks for the supported shells;
- upstream byte parity, including the escaping defects held out of `main`.

The specification already exists: `docs/posix-stdlib-contract.md`,
`docs/adr/0002-integration-workflow.md`, `docs/adr/0005-runtime-driven-serialization.md`,
`docs/BASELINE.md`, and the vendored `tests/upstream/test`.

### Validation strategy

- The vendored upstream suite takes `DIRENV_BIN`, so it runs unchanged against a
  native binary: `DIRENV_BIN=/path/to/port tools/run-upstream-tests.sh all`.
- The `tools/*-escape-check.sh` tools also accept a binary path.
- The Python clone stays as the reference implementation/oracle; when in doubt,
  compare both binaries on the same scenario.
- Project tests are coupled to `direnv.main`, so the CLI-level subset should be
  separated before reusing them for the port.

## Option A — C

**Fit:** any embedded Linux with a C toolchain; static linking against musl
gives a single small binary with no language runtime. Cross compilation uses the
usual per-target cross toolchains.

**Trade-offs:**

- Universal toolchain and target coverage, including architectures Zig does not
  support.
- Manual memory management raises the cost of a safe JSON/state implementation;
  string handling and ownership dominate the work.
- Needs zlib for gzenv (system library or a small vendored implementation);
  base64 and SHA-256 are straightforward to implement.
- Build system choice (make, meson or CMake) and per-target cross toolchains
  add setup work.

## Option B — Zig

**Fit:** embedded targets supported by `zig build -target <triple>`; one host
toolchain cross-compiles to all of them, with static binaries by default.

**Trade-offs:**

- Cross compilation is built in: no per-target cross toolchain to install.
- The standard library already covers the pieces the port needs: JSON,
  `std.compress.zlib`, `std.base64` and `std.crypto.hash.sha2`.
- Explicit allocators avoid C's manual `free` discipline, though memory is still
  managed by hand; no GC and no runtime dependency.
- The target set is limited to what the pinned Zig version supports, and the
  toolchain version has to be pinned because standard-library APIs move between
  releases.

## Decision criteria

| Dimension | C | Zig |
| --- | --- | --- |
| Target coverage | any target with a cross toolchain | targets supported by the pinned Zig version |
| Cross compilation | per-target toolchains | built into one toolchain |
| Runtime dependency | libc (and zlib) | none required by default |
| Standard library for JSON/zlib/hash | external or hand-written | included |
| Memory safety | manual | explicit allocators, no GC |
| Development speed | slower, more plumbing | faster for the protocol layer |

Choose **C** when a required target is outside Zig's support or when the
platform toolchain is already present. Choose **Zig** when a single host must
produce binaries for several supported targets and toolchain setup should stay
minimal.

## Suggested spike before deciding

1. Implement `version` plus `export bash` for one fixed `.envrc` in both
   languages, calling the existing `stdlib.sh` through `/bin/sh`.
2. Run the vendored bash/stdlib subsets against each binary with `DIRENV_BIN`.
3. Compare source size, stripped binary size, the command needed to cross-build
   from this host, and the effort spent.
4. Record the result here and pick one option before starting the full port.

## Phases after the decision

1. CLI skeleton: argument parsing, `version`, `hook`, `status`.
2. State and authorization: gzenv, content hashes, allow/deny files.
3. Runtime evaluation through the external POSIX sh and the verbatim Stdlib.
4. Export formats, shell hooks and the watch/dump file channel.
5. Remaining commands (`exec`, `dotenv`, `fetchurl`, `expand_path`, `prune`, ...).
6. Embedded packaging: static build, cross-build instructions and the acceptance
   suite in CI.

## Non-goals

- No change to the Python clone, its `VERSION`, `pkgver`, `pkgrel` or checksums.
- No external dependency added to the Python clone.
- No hook shim or wrapper around `bin/direnv`: the native port replaces it.
- No vendor test is modified or skipped to accommodate the port.

## References

- `docs/BASELINE.md` — POSIX shell portability and the release comparisons.
- `docs/posix-stdlib-contract.md` — cross-runtime contract and validated shells.
- `docs/adr/0005-runtime-driven-serialization.md` — watch/dump protocol.
- `tests/upstream/README.md` — how to run the vendored suite against any binary.
