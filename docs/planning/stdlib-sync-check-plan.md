# Plan: verify the verbatim Stdlib at version sync (#56)

## Problem

`AGENTS.md` requires `stdlib.sh` to be reused verbatim from the tracked upstream
release, and ADR-0005 adds a clone-owned overlay loaded after it. The first three
acceptance criteria of #56 are already met: ADR-0005 is recorded, the agent rules
document the controlled exception, and the overlay ships in the tarball and both
packages. The fourth is missing: nothing verifies that the copy of `stdlib.sh`
still matches upstream. The release workflow clones upstream at `v$VERSION` and
diffs the vendored tests, but never compares the Stdlib, so a hand-edited or
wrong-version library would ship silently.

A second, smaller issue: in `README.md` the sentence about the other shells sits
directly after the `### systemd` text without its own heading, so it reads as part
of that subsection.

## Goal

Make any drift in `stdlib.sh` fail the release, expose the same check for the
local version-sync procedure, and give the other shells their own README heading.

## Design

### 1. Local check: `tools/check-stdlib-sync.sh`

- Accept an optional `VERSION` argument; default to `VERSION` in
  `lib/direnv/main.py`. The argument is needed during sync, when `upstream/` is
  already on the new tag but `main.py` still carries the old version.
- Require the local read-only `upstream/` clone; if its checked-out tag is not
  the target, fail with an explicit `git fetch`/`git checkout` instruction. No
  network access from the script.
- Read the upstream file without touching the checkout:
  `git -C upstream show "v$VERSION:stdlib.sh" > "$tmp/upstream-stdlib.sh"`.
- Compare with `cmp -s` against `./stdlib.sh`, print both `sha256sum` values, and
  exit non-zero on drift. Use `mktemp` plus a trap, and English messages.

### 2. CI gate: `.github/workflows/release.yml`

Add a step immediately after "Clone upstream at the tracked release", where the
clone is already at `v$VERSION`:

```yaml
- name: Verify stdlib.sh matches the tracked release
  run: |
    git -C upstream show HEAD:stdlib.sh > /tmp/upstream-stdlib.sh
    cmp /tmp/upstream-stdlib.sh stdlib.sh
    sha256sum /tmp/upstream-stdlib.sh stdlib.sh
```

`cmp` turns any difference into a failed release. This adds no dependency and no
extra clone.

### 3. Procedure: `AGENTS.md`

In "Upstream version updates", step 4, run `tools/check-stdlib-sync.sh
<new-version>` after copying the new `stdlib.sh`; after the version bump in step
5, run it again with no arguments. State explicitly that the check covers only
the verbatim upstream `stdlib.sh`: `stdlib_overlay.sh` and `stdlib_posix.sh` are
clone-owned under ADR-0004/ADR-0005 and are deliberately excluded.

### 4. README heading

Give the other-shells sentence its own `### Other shells` subsection before
`## Supported commands`. Keep the existing Nushell, PowerShell, xonsh, murex and
systemd sections unchanged.

## Seams and testing decisions

- No `unittest` test: `upstream/` is untracked and absent from the installed
  package, so a test reading it would fail on a clean checkout or under
  `/usr/share/direnv/tests`. The gate belongs in CI plus the manual sync step.
- Do not add the check to `tools/make-dist.sh`: packaging must work without the
  reference clone.
- Positive check: run the script on the current tree with `VERSION=2.38.2`;
  both hashes are `9c8053bc8c5e4a10fb0de15311e5a01af1ab0b5906833e2d4f277d1e468a4253`.
- Negative check: in a temporary worktree, append a byte to `stdlib.sh` and
  confirm the script exits non-zero without modifying the real checkout.
- CI commands can be exercised locally against the existing `upstream/` clone.

## Steps

1. Add the script and run the positive and negative checks.
2. Add the CI step and exercise its commands locally.
3. Update the sync procedure in `AGENTS.md` and the README heading.
4. Run the full gates: project tests, upstream acceptance suites, `make-dist.sh`
   checksum verification. The tarball is unchanged because documentation and
   tooling are not part of its file list.

## Acceptance criteria

- [ ] The script exits 0 for an identical Stdlib and non-zero on drift, printing both hashes.
- [ ] The CI step fails the release when the Stdlib differs from the tag.
- [ ] `AGENTS.md` documents both invocations and the overlay exclusion.
- [ ] The README other-shells sentence has its own heading.
- [ ] No change to `stdlib.sh`, the vendored upstream tests, or runtime code.
- [ ] Full project and upstream suites stay green.

## Out of scope

- Recording a second, hardcoded expected hash in a tracked file.
- Checking the clone-owned overlay or POSIX Stdlib against upstream.
- Changing the version/`pkgrel` bump flow or the release workflow beyond this step.
- Fetching or installing the upstream clone automatically.

## Effort

One to two hours, including the negative check and the local CI-command run.
