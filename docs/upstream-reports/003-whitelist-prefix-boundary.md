# `whitelist.prefix` compares a string prefix, not a directory boundary

**Describe the bug**

`internal/cmd/rc.go:171-188` decides automatic authorization with
`strings.HasPrefix(path, prefix)`. The prefix is used as a plain string, with no
directory-boundary check and no trailing-slash normalization
(`internal/cmd/config.go:184-186` only expands `~`). A prefix such as
`/home/u/work` therefore authorizes `/home/u/workshop/.envrc` even though that
file is outside the directory the user intended to whitelist. This is a
configuration-semantics issue, not a memory-safety or sandbox escape: the fix
may be either documentation or a boundary-aware comparison.

**To reproduce**

Built from the unmodified sources at tag `v2.38.2` (`CGO_ENABLED=0 go build`):

1. Create two projects: `$BASE/work/project/.envrc` and
   `$BASE/workshop/project/.envrc`.
2. Write the configuration:

   ```toml
   [whitelist]
   prefix = ["$BASE/work"]
   ```

3. From `$BASE/workshop/project`, run `direnv status --json`. Do **not** run
   `direnv allow`.
4. Repeat from `$BASE/outside/project`.

A ready-made script is pinned at JF-soft/direnv commit `56a9bbb`:
https://github.com/JF-soft/direnv/blob/56a9bbb/tools/upstream-whitelist-prefix-check.sh
Run it as `upstream-whitelist-prefix-check.sh /path/to/direnv`; it exits 0 when
the behaviour is reproduced.

**Expected behavior**

Only Configuration files inside `$BASE/work/` are automatically authorized.
`$BASE/workshop/project/.envrc` should report `allowed: 1` (not allowed) until
the user grants **Authorization** explicitly.

**Observed behavior**

The sibling directory is authorized without any allow file, while an unrelated
directory is correctly blocked:

```
whitelist.prefix = /tmp/tmp.G7r2KPA35L/tree/work
sibling /tmp/tmp.G7r2KPA35L/tree/workshop/project/.envrc -> allowed=0
outside /tmp/tmp.G7r2KPA35L/tree/outside/project/.envrc -> allowed=1
```

Legend for `allowed`: `0 = Allowed`, `1 = NotAllowed`, `2 = Denied`.

The `status --json` output for the sibling contains
`"state": {"foundRC": {"allowed": 0, ...}}` and no file was created under
`$XDG_DATA_HOME/direnv/allow`.

**Environment**

- Linux 7.2.15-4-omarchy x86_64, Go 1.27.4
- Shell: GNU bash 5.3.20(1)-release
- `direnv version` reports `2.38.2`, built from `upstream/` at tag `v2.38.2`

**Impact**

**Authorization** is broader than configured: any sibling directory whose name
begins with the configured prefix runs its `.envrc` automatically. This matters
when a user whitelists a work directory and a similarly named sibling exists.

**Suggested fix**

Require a boundary: accept the exact directory or compare against
`filepath.Clean(prefix) + string(os.PathSeparator)`. Document the semantics
clearly if the current broad behavior is considered intentional.

**Related**

#926 and PR #931 (tilde expansion in whitelist paths) are about path expansion,
not prefix boundaries; they are closed and should not be treated as duplicates.
