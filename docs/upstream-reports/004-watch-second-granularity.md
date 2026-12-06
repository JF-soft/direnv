# Watch freshness misses changes made within the same second

**Describe the bug**

`internal/cmd/file_times.go:135` compares watched file freshness with
`stat.ModTime().Unix() != times.Modtime`, an integer number of seconds. Two
changes to a watched file within the same second have the same value, so direnv
does not consider the file stale and does not reload the applied environment.
`direnv status` does not run the check at all, so it cannot reveal the problem.

**To reproduce**

Built from the unmodified sources at tag `v2.38.2` (`CGO_ENABLED=0 go build`):

1. In a project, write an `.envrc` that watches a file and exports its content:

   ```sh
   watch_file target
   export VALUE=$(cat target)
   ```

2. Put `first` in `target`, run `direnv allow`, then `direnv export json`.
3. Save the returned `DIRENV_*` state and use it for the next `direnv export json`.
4. Rewrite `target` with `changed`, forcing its mtime to the **same integer
   second** as before (for example with `os.utime`).
5. Run `direnv export json` again with the saved state.
6. As a control, bump the mtime by two seconds and repeat step 5.

A ready-made script is pinned at JF-soft/direnv commit `56a9bbb`:
https://github.com/JF-soft/direnv/blob/56a9bbb/tools/upstream-watch-granularity-check.sh
Run it as `upstream-watch-granularity-check.sh /path/to/direnv`; it exits 0 when
the limitation is reproduced.

**Expected behavior**

A changed file triggers a **Reload** so the new value reaches the shell. If
second granularity is considered acceptable, it should be documented as a
limitation of the **Watch** mechanism.

**Observed behavior**

With the same integer mtime, `export` emitted no diff at all and `VALUE` stayed
`first`. With the two-second bump, the reload happened and `VALUE` became
`changed`:

```
same-second export: <empty>
control export:
{
  "DIRENV_DIFF": "...",
  "DIRENV_WATCHES": "...",
  "VALUE": "changed"
}
```

**Environment**

- Linux 7.2.15-4-omarchy x86_64, Go 1.27.4
- Shell: GNU bash 5.3.20(1)-release
- `direnv version` reports `2.38.2`, built from `upstream/` at tag `v2.38.2`

**Impact**

Fast successive edits to a watched file (common with formatters and generated
files) are silently ignored until the clock advances a second. **Authorization**
is unaffected: it uses content hashes, not mtimes.

**Suggested fix**

Record sub-second timestamps (nanoseconds where the filesystem supports them),
or compare content hashes when available. This report is narrowly about the
same-second blind spot; it is not a request to replace the whole mtime model.

**Serialized-state compatibility**

`FileTime.Modtime` is an `int64` currently filled from `stat.ModTime().Unix()`
(`internal/cmd/file_times.go:15,44`) and is serialized in `DIRENV_WATCHES`.
Switching to nanoseconds changes the meaning of that field, so already
serialized states would look enormously stale. Any fix should either version the
field, accept both seconds and nanoseconds when reading old states, or migrate
existing values; this is likely the first compatibility question a maintainer
will ask.

**Related**

- #1604 — "Any way to replace mtime for hash caching?", closed as *not planned*.
  This report does not ask for that change.
- #1155 — feature request for a time-based reload trigger; different scope.
