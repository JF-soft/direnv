# Vendored upstream acceptance suite

`test/` is a verbatim copy of `test/` from
[direnv/direnv](https://github.com/direnv/direnv) tag `v2.38.2`
(commit `28a73d1df3f387e16f3c7fa888c2a049e0059e7a`).

It is vendored so that the package `check()` step and CI can run the upstream
acceptance suite without a separate checkout. The files are MIT-licensed, like
the rest of this project (see `LICENSE`), and are never edited: a new upstream
release replaces the whole `test/` tree.

## Synchronizing

`upstream/` is the read-only reference clone (see `AGENTS.md`). After checking
it out at the tracked tag, replace the vendored tree:

```bash
rm -rf tests/upstream/test
mkdir -p tests/upstream
git -C upstream archive "v$VERSION" test | tar -x -C tests/upstream
```

`VERSION` is the value in `lib/direnv/main.py`; it must match the upstream tag
and `pkgver` in `aur/PKGBUILD`. Update the tag and commit above when it
changes.

## Expected output

The suite deliberately exercises failure paths: missing files, unauthorized
`.envrc` files, and scripts that exit non-zero. Red `direnv: ...` lines during
a run are therefore expected, not a sign that the clone is broken. The runner
prints a note at the start and `== <suite>: passed ==` after each suite; only a
non-zero exit status is a real failure.

## Running

Use the staging runner; it recreates the upstream repository layout expected by
`stdlib.bash` (`stdlib.sh`, a `README.md` placeholder and `direnv` next to
`test/`):

```bash
tools/run-upstream-tests.sh          # stdlib + bash (required)
tools/run-upstream-tests.sh all      # every suite whose shell is installed
```

To run the same suite against the real direnv reference:

```bash
DIRENV_BIN=/path/to/direnv tools/run-upstream-tests.sh all
```
