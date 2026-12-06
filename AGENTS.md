# AGENTS.md — direnv clone in Python (Linux; MSYS2 target)

## Goal

A compatible direnv clone written in Python, intended for use with xonsh (and
bash) on Linux and inside the MSYS2 `msys` environment.

**Acceptance criterion:** pass the upstream test suite that applies to a clone
without exceptions, run **without modifying it** against this program:

- `test/direnv-test.bash`
- the stdlib tests (`test/stdlib.bash`, `test/strict_env_test.bash`, and any
  others under `test/`)
- `test/direnv-test.fish`, `test/direnv-test.elv`, `test/direnv-test.zsh`,
  `test/direnv-test.tcsh`, `test/direnv-test.ps1`, and `test/direnv-test.mx`
  where the shell can be installed and run. On Linux all six pass
  (PowerShell 7.2+, murex); under MSYS2 they are optional.

The suite is vendored verbatim in `tests/upstream/test` and run with
`tools/run-upstream-tests.sh`. Not applicable: `go test` and `go fmt` (they
test Go internals); upstream's shellcheck target covers its shell scripts, not
this clone. The upstream suite does have zsh and tcsh tests; both pass. The
tcsh escape defect for control characters, UTF-8, and `"` values is separate,
inherited from upstream, and tracked in issue #16.

## Environment constraints

- The clone runs on Linux (current development and validation) and targets the
  MSYS2 `msys` environment with the msys Python (`pacman -S python`). It uses
  neither Go nor native `.exe` binaries.
- Go is not a runtime or build dependency of the clone. It is used only to
  build the reference direnv for `docs/BASELINE.md`: the system Go on Linux and the
  UCRT64 Go under MSYS2.
- Python standard library only.
- `.envrc` files are evaluated with `bash` (the msys `bash` under MSYS2).
  POSIX paths.
- A child process cannot modify the environment of the shell that launched it:
  the program prints the changes and the shell hook applies them.
- License: direnv is MIT. If `stdlib.sh` or any upstream test is reused, keep
  its copyright and license notice.

## Structure

```
bin/direnv      # the launcher (executable, named `direnv`; tests invoke it by
                # name). It locates the implementation package and imports
                # direnv.main so Python reuses its precompiled bytecode (#22)
lib/direnv/     # the implementation package, with main.py as public entry
                # point and core/, runtime/, shells/ and commands/ inside it
                # (`python3 lib/direnv/main.py ...` runs it directly)
stdlib_overlay.sh # clone-owned Bash overlay loaded after the verbatim stdlib.sh
stdlib_posix.sh # clone-owned POSIX stdlib, joined by the Compatibility contract
tests/          # project tests (unittest) and tests/upstream/test, a verbatim
                # copy of the upstream acceptance suite
man/            # man pages (direnv.1 adapted from upstream; stdlib/fetchurl copied)
docs/           # benchmark plan (issues-benchmarks.md; the measured results
                # live in docs/BASELINE.md)
tools/          # helper scripts (make-dist.sh builds the source tarball;
                # run-upstream-tests.sh stages and runs the vendored suite;
                # benchmark.sh measures startup/export/cd latency;
                # tcsh-escape-check.sh reproduces the tcsh escape analysis)
aur/            # AUR packaging: PKGBUILD, builds from the source tarball
msys2/          # MSYS2 packaging for the MSYS environment (MSYSTEM=MSYS):
                # PKGBUILD, same source tarball and layout as the AUR package
.github/        # CI: release workflow (runs suites, generates the release asset)
upstream/       # read-only git clone of direnv/direnv (reference and sync source)
README.md       # user-facing documentation
docs/BASELINE.md     # results of the suite against the real direnv (Linux now;
                     # MSYS2 pending)
docs/PLANNING.md     # project status and pending work, with checkboxes
AGENTS.md
```

## The upstream/ directory

`upstream/` is **not part of this repository**. It must be created locally with
a plain clone of direnv/direnv (see Work process, step 1):

```bash
git clone https://github.com/direnv/direnv upstream/
```

It is never tracked: `.gitignore` already excludes it and it must never be
`git add`-ed or pushed. It stays read-only; only `git fetch` / `git checkout`
inside it to move between upstream versions (see Upstream version updates).

The acceptance suite itself is tracked separately, as a verbatim copy in
`tests/upstream/test` (see `tests/upstream/README.md`). `upstream/` remains the
reference and the source for that copy; the tests do not depend on it at run
time.

## direnv compatibility

Replicate direnv behavior unless a test requires otherwise:

- CLI: `hook`, `export` (`bash` and `json` formats first), `allow`, `deny`
  (with the `block` and `revoke` aliases), `status`, `reload`, `exec`,
  `dotenv`, `watch`, `fetchurl`, `expand_path`, `stdlib`, `version`, and
  anything else found while reading the tests. The definitive list comes from
  reading `tests/upstream/test/` and the manual (`man direnv`).
- Files: `$XDG_CONFIG_HOME/direnv/direnv.toml`,
  `$XDG_CONFIG_HOME/direnv/direnvrc`, `$XDG_CONFIG_HOME/direnv/lib/*.sh`,
  and authorizations in `$XDG_DATA_HOME/direnv/allow` (by default
  `$HOME/.local/share`).
- State variables: use the same ones as direnv (`DIRENV_DIR`, `DIRENV_DIFF`,
  `DIRENV_WATCHES`, ...). Verify the exact names and formats against the tests
  and the real direnv, not from memory.
- stdlib: reuse `stdlib.sh` from upstream without modifying it, and implement
  the subcommands it calls. The Bash overlay is clone-owned and loaded after
  the verbatim file; changing it changes the Bash Runtime identity and
  invalidates its authorizations. It ships in the tarball and both packages.
- Authorization: a `.envrc` (or `.env`) only runs if it was authorized with
  `allow`; if its content changes, it must be authorized again.

## Work process

1. **Baseline.** Clone `direnv/direnv` into `upstream/` and check it out at the
   tracked tag. Build the real direnv (`CGO_ENABLED=0`; system Go on Linux,
   UCRT64 Go under MSYS2) and run the vendored suite against it with
   `DIRENV_BIN=/path/to/real/direnv tools/run-upstream-tests.sh all`. Record
   in `docs/BASELINE.md` what passes and what fails, and why.
2. **Read the tests.** Before writing code, read `tests/upstream/test/` (and
   `upstream/` for the reference sources) and determine how the executable is
   located (through `PATH` or a relative path) so that the `bin/direnv`
   launcher can be exposed without editing the tests.
3. **Advance test by test.** Pick one failing test, implement the minimum,
   run the full suite, repeat.
4. **Project tests** in `tests/` for anything the upstream suite does not cover
   (for example, the xonsh hook).

Run the suite against the clone from the repository root (Linux now; a `msys`
shell for the Windows stage):

```bash
tools/run-upstream-tests.sh          # required: stdlib + bash
tools/run-upstream-tests.sh all      # every suite whose shell is installed
python -m unittest discover tests
```

## Upstream version updates

Upstream `direnv/direnv` releases are the source of truth. When a new stable
version is published, follow this policy:

1. **Watch.** Periodically check upstream releases
   (`git ls-remote --tags upstream/` or `gh release list -R direnv/direnv`).
   The current compatible version lives in `VERSION` inside
   `lib/direnv/main.py`,
   `pkgver` in `aur/PKGBUILD`, and `pkgver` in `msys2/PKGBUILD`; they must
   stay in sync with the upstream stable release the clone tracks, and git
   tags follow that same version.
2. **Sync the reference.** On each new stable release, update the read-only
   `upstream/` clone (`git -C upstream fetch && git -C upstream checkout
   <tag>`). `upstream/` is never modified beyond that.
3. **Diff-driven review.** Diff the old and new tags to find behavior changes:
   `internal/cmd/`, `internal/gzenv/`, `pkg/dotenv/`, `stdlib.sh`, and `test/`.
   Port the relevant behavior to `lib/direnv/main.py` in small steps, rerunning the
   full acceptance suite after each one.
4. **stdlib.sh and the tests are replaced verbatim.** If `stdlib.sh` changed
   upstream, copy the new file over `stdlib.sh` unmodified (keeping its
   copyright notice) and adapt `lib/direnv/main.py` to any new subcommands it calls.
   Replace `tests/upstream/test` with the new tag's `test/` tree:

   ```bash
   VERSION=$(sed -n 's/^VERSION = "//p' lib/direnv/main.py | tr -d '"')
   rm -rf tests/upstream/test
   mkdir -p tests/upstream
   git -C upstream archive "v$VERSION" test | tar -x -C tests/upstream
   ```

   Update the tag and commit in `tests/upstream/README.md`. Never hand-edit
   either copy.
5. **Bump the version.** Update `VERSION` in `lib/direnv/main.py`, `pkgver` in
   `aur/PKGBUILD`, and `pkgver` in `msys2/PKGBUILD` to the new upstream
   stable version only after the full suite passes; one commit per version
   bump. Changes of the clone itself on the same upstream version bump
   `pkgrel` instead. Tag every release as `v<pkgver>` (upstream bumps) or
   `v<pkgver>-<pkgrel>` (clone-only changes); the release and its source
   tarball asset are generated by the `.github/workflows/release.yml`
   workflow on tag push, never uploaded by hand.
6. **Record the outcome.** Update `docs/BASELINE.md` (what passes/fails against the
   new version) and check off the relevant items in `docs/PLANNING.md`.
7. **If a test breaks.** Do not modify, skip, or mark upstream tests as
   expected; report the mismatch, implement the upstream behavior, and keep
   the suite green. If the failure is platform-specific, document it in
   `docs/BASELINE.md` and open an issue.

## xonsh integration

`direnv hook xonsh` generates the Python hook; wire it in `~/.xonshrc` with:

```python
execx($(direnv hook xonsh))
```

The hook runs `direnv export json`, applies the diff to `XSH.env`, and
updates on `events.on_chdir`. It passes `XSH.env.detype()` to the subprocess:
xonsh does not sync `XSH.env` into `os.environ`, so without it direnv would
not see `DIRENV_DIFF`/`DIRENV_WATCHES` and would never unload or reload.

Performance: creating processes in msys is slow. If there is no `.envrc` in the
hierarchy and no state is loaded, exit without launching bash.

## Packaging

The AUR package lives in `aur/PKGBUILD` and builds from a source tarball, not
from the working tree:

```bash
tools/make-dist.sh          # creates aur/direnv-$pkgver.tar.gz and refreshes sha256sums
(cd aur && makepkg -si)     # check() runs the project and upstream suites
```

`tools/make-dist.sh` refuses to build if `VERSION` in `lib/direnv/main.py` does not
match `pkgver` in `aur/PKGBUILD`. When the project gets published (GitHub
release or PyPI), the `source` array in `aur/PKGBUILD` changes to the release
URL and `prepare()` is the place for any post-extraction adjustment; the rest
of the packaging flow stays the same.

The MSYS2 package lives in `msys2/PKGBUILD` and is built from the same source
tarball with the MSYS2 conventions: `arch=('any')`, `license=('spdx:MIT')`,
`depends=('python' 'bash')`, and no `provides`/`conflicts` (unlike the AUR
package, there is no stock `direnv` package in the MSYS2 repositories to
conflict with). Its `source` URL and `sha256sums` are the exact mirror of
`aur/PKGBUILD`, and its `pkgrel` matches the release pkgrel that published
the tarball: while the same maintainer handles both packages, bump `pkgrel`
in both files together on every clone-only change. `tools/make-dist.sh`
validates that sync and refreshes both checksums. Build it from an
`MSYSTEM=MSYS` shell:

```bash
cd msys2 && makepkg -si
```

## Release metrics

Every released `v<pkgver>-<pkgrel>` gets a section in
`docs/RELEASE-METRICS.md`: the Go reference (tag, commit, toolchain), the
Python/bash/dash versions and kernel, and the benchmark tables (the previous
`pkgrel` of the same `pkgver`, the Go reference and the startup floor). Append
a new section on every release; `docs/BASELINE.md` keeps the full historical
investigation and is not rewritten.

## Verifying an installed package

The release tarball contains the code as of the tag: commits that only touch
documentation or packaging metadata do not change it. After installing
(`makepkg -si` or `pacman -U`), confirm the installed files are the latest
developed code and that the installed copy passes its own tests:

```bash
# The installed launcher, module and stdlib are byte-identical to the
# working tree
sha256sum bin/direnv /usr/bin/direnv lib/direnv/main.py /usr/lib/direnv/main.py \
          stdlib.sh /usr/share/direnv/stdlib.sh

# The precompiled bytecode must exist next to the module (generated by the
# package build with `python3 -m compileall /usr/lib/direnv`)
ls /usr/lib/direnv/__pycache__/

# The package ships the project tests; run them against the installed
# binary (they find it through PATH)
cd /usr/share/direnv/tests && python3 -m unittest discover .

# The stdlib is discovered at /usr/share/direnv/stdlib.sh; wire the hook in
# ~/.bashrc of the MSYS shell with: eval "$(direnv hook bash)"
```

## Rules for agents

- **Do not rush into implementation.** Plan first and discuss the approach
  with the user before writing code; even well-intentioned quick changes may
  need to be undone.
- **Do not modify, skip, or mark as expected any upstream test.** If a test
  fails with the real direnv on the platform recorded in `docs/BASELINE.md`, it is
  not an exception that may be decided unilaterally: report it and wait for
  confirmation.
- Never run an `.envrc` without prior authorization.
- Do not write outside the repository or direnv's data and configuration
  directories.
- Do not add external dependencies.
- Do not assume output formats, variable names, or direnv behavior: verify them
  by reading the tests and trying the real direnv.
- Small changes, with the full suite run after each one.
- **Development artifacts must be in English:** code comments, docstrings,
  console messages, commit messages, and documentation (including `AGENTS.md`,
  `docs/BASELINE.md`, and `docs/PLANNING.md`).

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues for `JF-soft/direnv` (via the `gh` CLI). See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage labels are used as-is. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` plus `docs/adr/` at the repo root. See `docs/agents/domain.md`.
Planning for future improvements: documents are stored in `docs/planning/`, read them when asked about future development.