# Benchmark issues for the MSYS2 port

Four issues, ordered from the most basic measurement to the work that depends
on the results. Suggested labels for all of them: `performance`, `msys2`,
`benchmark`.

> **Status (2026-11-30):** the four procedures were filed as
> [#17](https://github.com/JF-soft/direnv/issues/17),
> [#18](https://github.com/JF-soft/direnv/issues/18),
> [#19](https://github.com/JF-soft/direnv/issues/19) and
> [#20](https://github.com/JF-soft/direnv/issues/20), then closed as
> completed after the first run. The measured results are in `BASELINE.md`,
> under "Benchmarks", for MSYS2 and for native Omarchy; `tools/benchmark.sh`
> reproduces them, including the startup floor. This file is kept as the
> design record.

Dependencies:

```
1. Startup floor ──► 2. Export by scenario ──► 4. Fast path (no .envrc)
                                    └────────► 3. cd latency in xonsh
```

## Common requirements

- Record every result in `BASELINE.md`, in the MSYS2 section, with the same
  fields as its existing "Environment" subsection: Windows version,
  `msys2-runtime`, `MSYSTEM`, msys Python, GNU bash, xonsh, and (when the
  native reference is used) the Go version and the direnv version it was
  built from.
- Use 20 runs per measurement and report minimum, median and maximum in
  milliseconds. Discard nothing; if there is an outlier, say so. The helper
  below uses the lower middle value as the median for an even run count.
- Run the measurements on an otherwise idle machine, in an `msys` shell, with
  the same checkout and the same Python for every run of a series.
- Record the Linux environment explicitly: native Omarchy (initial
  development) or WSL2 (Linux cross-check from the Windows host). Do not mix
  the two in one table.
- Record the xonsh version when issue 3 runs.
- Do not change behavior in these issues, except issue 4 (and only if the
  data justify it).

Helper for the measurements (bash 5.0+ for `$EPOCHREALTIME`; no `bc` or
`hyperfine` needed):

```bash
bench() {  # usage: bench N command [args...]
  local n=$1; shift
  local i s e
  local -a t=()
  for ((i = 0; i < n; i++)); do
    s=${EPOCHREALTIME//[.,]/}         # microseconds; accepts . or ,
    "$@" >/dev/null 2>&1 || true      # scenario C is expected to fail
    e=${EPOCHREALTIME//[.,]/}
    t+=($(( (e - s) / 1000 )))        # milliseconds
  done
  printf '%s\n' "${t[@]}" | sort -n |
    awk '{a[NR]=$1} END {printf "min %d  median %d  max %d ms\n", a[1], a[int((NR+1)/2)], a[NR]}'
}
```

`${EPOCHREALTIME//[.,]/}` is required on locales that use a comma as the
decimal separator (for example `es_ES`); the plain `${EPOCHREALTIME/./}`
leaves the comma and the arithmetic fails. The `|| true` is required because
the unauthorized `.envrc` scenario exits non-zero by design.

---

## Issue 1 — Measure the process-startup floor on MSYS2 (#17)

### Context

MSYS2 creates processes through an emulated `fork`, which is slow. The
performance note in `BASELINE.md` records that `direnv export` went from about
1.3 s to about 0.83 s under MSYS2, but it does not say which scenario that
figure belongs to. Before optimizing anything we need to know how much of that
time is the unavoidable cost of starting the interpreters, and how much is
the clone's own work.

### Task

Measure, in an `msys` shell, the time to start:

1. `bash -c :`
2. `python3 -c pass`
3. `python3 -c "..."` importing exactly what the clone imported eagerly at
   start-up when this was written (`base64`, `hashlib`, `json`, `os`, `re`,
   `shutil`, `stat`, `subprocess`, `sys`, `tempfile`, `time`, `zlib`,
   `dataclasses.dataclass`, `typing.Optional`). Since #21 the module imports
   these lazily, so the row is a fixed reference point, not the current
   startup cost
4. `direnv version` (the cheapest real command of the clone: interpreter,
   imports and argument dispatch, no `.envrc` work)

Optionally, run `python3 -X importtime bin/direnv version` and list the most
expensive imports.

### Acceptance criteria

- A table in `BASELINE.md` (MSYS2 section, subsection "Startup floor") with
  min / median / max for each of the four commands.
- One or two sentences of conclusion: how much of the ~0.83 s figure is the
  floor (items 1 and 2 together) and how much is import cost (item 3 minus
  item 2).
- The environment fields from the common requirements.

---

## Issue 2 — Benchmark `direnv export json` by scenario (#18)

*Depends on: "Measure the process-startup floor on MSYS2".*

### Context

The cost of `direnv export` depends strongly on what it has to do. The code
already returns before launching bash when there is no `.envrc` and no loaded
state, and other paths (first load, blocked file, unchanged state, unload) do
different amounts of work. A single figure hides this. The shell hook runs
`export` on every directory change, so the relevant numbers are per scenario.

### Task

Measure `direnv export json` in these scenarios, in the same temporary
directory tree:

| | Scenario | Setup |
| --- | --- | --- |
| A | No `.envrc` in the hierarchy, no loaded state | empty directory **outside any ancestor that contains `.envrc`**, no `DIRENV_*` variables; do not use a subdirectory of B |
| B | Authorized `.envrc`, first load | `.envrc` with `export FOO=bar`, then `direnv allow` |
| C | Unauthorized `.envrc` | same file, never allowed (or `direnv deny`) |
| D | Unchanged `.envrc`, state already loaded | B itself; run `eval "$(direnv export bash)"` first so the `DIRENV_*` state is in the environment, then measure |
| D2 | `.envrc` inherited from a parent directory | subdirectory of B; load the state as in D, then measure from the subdirectory |
| E | Unload (optional) | after D2, `cd` to a directory without `.envrc` keeping the state in the environment |

Measure three targets with the same helper and the same scenarios:

1. the clone on MSYS2 (`msys` shell);
2. the clone on Linux: native Omarchy during initial development, or WSL2 when
   verifying from the Windows host; record which environment was used;
3. the real Go direnv v2.38.2 built as a native Windows executable (UCRT64
   Go, `CGO_ENABLED=0`), as a timing reference only. Its output differs (the
   `PATH` rewrite documented in `BASELINE.md`) and it fails parts of the
   suite, so compare time, not behavior.

### Acceptance criteria

- A table in `BASELINE.md` with scenarios A–E (E optional) by three targets,
  min / median / max.
- A short reading of the table: where the clone is slower than the floor from
  issue 1 plus the real work, and how it compares with the native reference.
- The environment fields from the common requirements.

---

## Issue 3 — Measure end-to-end `cd` latency in xonsh (#19)

*Depends on: "Benchmark `direnv export json` by scenario" (to separate the
cost of `export` from the cost of the shell integration).*

### Context

The number that matters in daily use is not the time of `direnv export` alone
but what happens between typing `cd` and getting the prompt back, including
xonsh and the hook. This is the latency the person actually feels.

### Task

In xonsh on MSYS2, with the hook installed (`execx($(direnv hook xonsh))`):

1. Read the output of `direnv hook xonsh` to identify which event triggers
   the export (directory change, pre/post command, or prompt).
2. Time the full cycle for these transitions, 20 repetitions each, cold (first
   `cd` after starting the shell) and warm:
   - entering a directory with an authorized `.envrc`;
   - moving between subdirectories of that project;
   - leaving to a directory without `.envrc` (unload);
   - moving between two directories that have no `.envrc` (the common case
     for anyone with the hook installed globally).
3. If the hook runs at prompt time, time the handler directly (or the whole
   command-plus-prompt cycle) so the measurement includes it.

A starting point for the measurement from inside xonsh:

```python
import time

def bench_cd(start, target, n=20):
    ts = []
    cd @(start)
    for _ in range(n):
        t0 = time.perf_counter()
        cd @(target)
        ts.append((time.perf_counter() - t0) * 1000)
        cd @(start)          # reset, outside the measurement
    ts.sort()
    mid = ts[(len(ts) - 1) // 2]
    print(f"min {ts[0]:.0f}  median {mid:.0f}  max {ts[-1]:.0f} ms")
```

(Adjust it to the event found in step 1: if the export runs after the
command, the timing must include that part. With xonsh 0.25.0 the
`events.on_chdir` handler runs synchronously inside `cd`, so this timing
includes the hook. A cold first `cd` is a single sample per shell, so repeat
it in `n` fresh xonsh processes instead of `n` times in one process;
`tools/benchmark.sh` does this.)

### Acceptance criteria

- A table in `BASELINE.md` with cold and warm min / median / max for each
  transition.
- The difference between these figures and the corresponding scenarios of
  issue 2, which is the overhead of xonsh and the hook.
- A latency target decided by the maintainer and recorded next to the
  results, so later changes can be judged against it. Current target:
  **< 250 ms** for the common `cd` (no `.envrc`, warm project, unload) and
  **< 1 s** for a project load.

---

## Issue 4 — Reduce latency when there is no `.envrc` (fast path) (#20)

*Depends on: issues 1 and 2. Do this one only if the data justify it.*

### Context

`cmd_export` already exits early, before launching bash, when no `.envrc` is
found and no state is loaded (`loaded_rc is None and not to_load and not
env.get(DIRENV_DIFF)`). So, in scenario A, bash is not the cost. What remains
is the interpreter start-up, the module imports and whatever runs before
`cmd_export` is reached (for example, building the configuration, which may
read and parse `direnv.toml`). This is the most frequent case for anyone who
installs the hook globally: most directories have no `.envrc`.

### Task

1. Take scenario A from issue 2 and compare it with the floor from issue 1. If
   the difference is small, close this issue with the data and no change.
2. Otherwise, find where the time goes (`python3 -X importtime`, and checking
   what happens before the early return) and evaluate:
   - importing modules lazily, inside the functions that use them (candidates:
     `hashlib`, `tempfile`, `zlib`, `shutil`, `subprocess`, `dataclasses`);
   - not parsing `direnv.toml` until a code path needs it, if it is currently
     parsed before the early return.
3. Keep behavior identical. Do not trade correctness for speed.

### Acceptance criteria

- The upstream suites `test/stdlib.bash` and `test/direnv-test.bash` pass
  without modification on Linux and on MSYS2, and the project tests
  (`python -m unittest discover tests`) still pass.
- Scenario A re-measured with the same method, with before and after figures
  in `BASELINE.md`.
- If no change is made, a short note in the issue with the measured
  difference that justified closing it.

### Result

Executed on MSYS2 on 2026-11-30: scenario A was 164 ms (158-172 ms) and
`direnv version` was 165 ms (159-171 ms), so the fast path is already at the
interpreter floor. Closed without a code change; the measurements are in
`BASELINE.md` under "Benchmarks".
