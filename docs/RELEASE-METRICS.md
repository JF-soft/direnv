# Release metrics

Living, append-only log of the measurements published with each release. Add
one `## v<pkgver>-<pkgrel>` section per release; never rewrite an existing
section. `docs/BASELINE.md` keeps the full history of investigations,
prototypes and one-off measurements — this file records only what was shipped,
with the versions needed to make the numbers comparable.

Each section records four things:

1. **Identity**: tag, date, commit, `pkgver`, `pkgrel`, source-tarball sha256.
2. **Go reference**: the native binary the clone is compared against — upstream
   tag/commit, Go toolchain, build flags.
3. **Toolchain matrix**: Python (clone), bash, dash, Go (reference), OS/kernel,
   xonsh. The same `pkgver` with a different `pkgrel` is only comparable when
   these match; a Python upgrade between `pkgrel`s must be recorded explicitly.
4. **Measurements**: the previous `pkgrel` of the same `pkgver`, the Go
   reference, and the startup floor.

## How to record a new release

1. Build the reference at the tracked upstream tag and record its tag, commit
   and `go version`:
   `git -C upstream checkout v$VERSION && CGO_ENABLED=0 go build -o <path> .`
2. Record `python3 --version`, `bash --version`, `dash --version` (or the POSIX
   shell used), `uname -r` and, if the hook is measured, `xonsh --version`.
3. Run the comparisons back to back, 20 runs each, no discarded runs:
   - `tools/benchmark.sh -n 20 -r /usr/bin/direnv` (previous `pkgrel`)
   - `tools/benchmark.sh -n 20 -r <go-binary>` (Go reference)
   - repeat both with `DIRENV_RUNTIME=posix DIRENV_POSIX_SH=/usr/bin/dash`
   - the startup floor comes from the same script; `version` is timed
     separately because `-r` compares export scenarios only.
4. Append the section with the four tables below, noting any Python/toolchain
   change since the previous `pkgrel`. Refresh the charts in `docs/planning/`.
5. Commit the section with the release. Keep the full investigation history in
   `docs/BASELINE.md`; do not move it here.

## v2.38.2-15

### Identity

| Field | Value |
| --- | --- |
| Tag | `v2.38.2-15` |
| `pkgver` / `pkgrel` | `2.38.2` / `15` |
| Released | 2026-12-06 |
| Tag commit | `9648939` (merge of PR #62) |
| Source tarball sha256 | `70a056e1458bddfb5ac507b69c0f5a7606ec1c2119c10824b56528c0eaac12d6` |
| Clone reports | `2.38.2` |

### Go reference

| Field | Value |
| --- | --- |
| Upstream | `direnv/direnv` tag `v2.38.2`, commit `28a73d1` |
| Toolchain | Go 1.27.4 |
| Build | `CGO_ENABLED=0 go build` (static native Linux binary) |
| Binary reports | `2.38.2` |

### Toolchain matrix (Omarchy / native Linux)

| Component | Version |
| --- | --- |
| OS / kernel | Omarchy (Arch Linux), `7.2.15-4-omarchy`, x86_64 |
| Python (clone) | 3.14.8 (`/usr/bin/python3`) |
| bash | GNU bash 5.3.20 |
| dash (POSIX runtime) | 0.5.13.4 |
| Go (reference build) | 1.27.4 |
| xonsh | 0.24.2 (hook not measured in these runs) |

MSYS2 and WSL2 used msys/WSL Python 3.14.10 on other machines and `pkgrel`s;
those numbers are not comparable with this matrix and stay in
`docs/BASELINE.md`.

### Same `pkgver`, different `pkgrel` (-14 → -15)

Both columns were measured on the same machine with **Python 3.14.8**, so the
difference comes from the clone's code (runtime-driven serialization and the
`-S` launcher), not from a Python upgrade. Values are `min / median / max` in
milliseconds, 20 runs back to back, no run discarded.

| Scenario | 2.38.2-14 bash | 2.38.2-15 bash | Δ median | 2.38.2-14 posix | 2.38.2-15 posix | Δ median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `version` (floor) | 11 / 11 / 11 | 8 / 8 / 8 | -3 ms | 11 / 11 / 12 | 8 / 8 / 9 | -3 ms |
| A: no `.envrc`, no state | 18 / 18 / 19 | 13 / 13 / 14 | -5 ms | 17 / 18 / 18 | 13 / 13 / 14 | -5 ms |
| B: authorized `.envrc`, first load | 100 / 102 / 104 | 45 / 45 / 47 | -56% | 95 / 97 / 101 | 42 / 43 / 43 | -56% |
| C: unauthorized `.envrc` | 24 / 25 / 25 | 19 / 20 / 20 | -5 ms | 24 / 25 / 26 | 19 / 19 / 20 | -6 ms |
| D: unchanged `.envrc`, state loaded | 24 / 25 / 26 | 19 / 19 / 20 | -6 ms | 23 / 24 / 25 | 19 / 19 / 20 | -5 ms |
| D2: inherited `.envrc` from a subdirectory | 24 / 25 / 25 | 19 / 19 / 20 | -6 ms | 25 / 25 / 25 | 19 / 19 / 20 | -6 ms |
| E: unload | 24 / 24 / 25 | 19 / 19 / 20 | -5 ms | 25 / 25 / 26 | 19 / 19 / 21 | -6 ms |

The first load falls by 56% in both runtimes; the other scenarios improve by
3-6 ms and none regress. Chart: `docs/planning/benchmark-baseline-vs-next.svg`.

### Against the Go reference

Values are `min / median / max` in milliseconds; the ratio uses medians. The
native binary sits at the 1 ms timer floor on every path without state, so
those ratios are lower bounds.

**Bash runtime**

| Scenario | upstream (Go) | v2.38.2-15 | ratio |
| --- | ---: | ---: | ---: |
| `version` (floor) | 1 / 1 / 1 | 8 / 8 / 8 | 8x |
| A: no `.envrc`, no state | 0 / 1 / 1 | 13 / 13 / 14 | 13x |
| B: authorized `.envrc`, first load | 10 / 11 / 11 | 45 / 45 / 46 | 4x |
| C: unauthorized `.envrc` | 1 / 1 / 1 | 19 / 20 / 21 | 20x |
| D: unchanged `.envrc`, state loaded | 1 / 1 / 1 | 19 / 19 / 20 | 19x |
| D2: inherited `.envrc` from a subdirectory | 1 / 1 / 1 | 19 / 19 / 20 | 19x |
| E: unload | 1 / 1 / 1 | 19 / 19 / 20 | 19x |

**POSIX runtime (dash)**

| Scenario | upstream (Go) | v2.38.2-15 | ratio |
| --- | ---: | ---: | ---: |
| `version` (floor) | 1 / 1 / 1 | 8 / 8 / 9 | 8x |
| A: no `.envrc`, no state | 1 / 1 / 1 | 12 / 13 / 14 | 13x |
| B: authorized `.envrc`, first load | 10 / 11 / 11 | 42 / 43 / 43 | 4x |
| C: unauthorized `.envrc` | 1 / 1 / 1 | 19 / 19 / 21 | 19x |
| D: unchanged `.envrc`, state loaded | 1 / 1 / 1 | 19 / 19 / 21 | 19x |
| D2: inherited `.envrc` from a subdirectory | 1 / 1 / 1 | 19 / 20 / 20 | 20x |
| E: unload | 1 / 1 / 1 | 19 / 20 / 21 | 20x |

The clone's fixed cost is the Python interpreter plus the module import
(~8 ms), which explains the 8-20x gap on the paths without state. A first load
costs 11 ms upstream and 45 ms (Bash) or 43 ms (POSIX) in the clone, about 4x.
Chart: `docs/planning/benchmark-upstream-vs-next.svg`.

### Startup floor

Output of `tools/benchmark.sh` (`print_startup_floor`), re-measured 2026-12-06
on the same machine with the modular layout; 20 runs by default.

| Command | min | median | max |
| --- | ---: | ---: | ---: |
| `bash -c :` | 0 | 0 | 0 |
| `python3 -c pass` | 7 | 7 | 9 |
| `python3 -c "import ..."` (the eager imports removed by #21) | 30 | 31 | 33 |
| `python3 -c "compile(...)"` (the implementation source only) | 10 | 10 | 12 |
| `python3 <clone> version` | 9 | 9 | 9 |
| `direnv version` (through the shebang) | 8 | 8 | 9 |

The floor is the interpreter start (~8 ms) plus the launcher (~1 ms to import
the precompiled module). The compile row now measures the modular entry point
`lib/direnv/main.py` (10 ms, down from 23 ms for the old single-file module).

### Notes

- The release keeps upstream byte parity: the vim, systemd and tcsh escaping
  ports are held on the `escaping-fixes` branch and are not in `v2.38.2-15`.
  They do not touch the bash/posix export paths measured here.
- The `-14 → -15` and Go comparisons are two separate 20-run passes of the
  same final code; the first-load maximum differs by 1 ms (45/45/47 vs
  45/45/46). Medians agree; this is run-to-run noise.
- `version` is timed separately because `-r` compares export scenarios only.
- The JSON medians and charts live in `docs/planning/`; `docs/BASELINE.md`
  holds the full investigation history.

### Sources

- `docs/BASELINE.md` — "Final implementation on Omarchy (#60)", startup floor
  and environment.
- `docs/planning/benchmark-baseline-vs-next.md` — -14 vs -15 deltas and chart.
- `docs/planning/benchmark-upstream-vs-next.md` — Go comparison and chart.
