#!/usr/bin/env bash
# Build the source tarball consumed by aur/PKGBUILD and msys2/PKGBUILD.
#
# Both packages must build from a source tarball, not from a working tree.
# Until the project is published (GitHub release / PyPI), this script creates
# the tarball next to the AUR PKGBUILD and refreshes the sha256sum in both
# PKGBUILDs (the MSYS2 package mirrors the AUR source URL and checksum). Run
# it as the first step of every packaging iteration:
#
#     tools/make-dist.sh
#     (cd aur && makepkg -si)   # Linux/AUR
#     (cd msys2 && makepkg -si) # MSYS2, from an MSYSTEM=MSYS shell
#
# The tarball is deterministic across Linux machines, but not across file
# systems: the worktree of a Windows checkout cannot reproduce the Linux
# file modes (the vendored test files' exec bits are emulated by content on
# NTFS), so on Windows build it from a git clone inside WSL2 instead and
# copy the resulting sha256 into the two PKGBUILDs.
#
# When a release is published, the source URL in both PKGBUILDs switches to
# the release asset and this script keeps working as a local source snapshot.
set -euo pipefail

if [ "${OSTYPE:-}" = cygwin ]; then
  echo "error: this script must run on Linux; on Windows use a git clone in" >&2
  echo "       WSL2 (the NTFS checkout cannot reproduce the Linux tarball):" >&2
  echo "         git clone <this repo> ~/devel/direnv && cd ~/devel/direnv" >&2
  echo "         tools/make-dist.sh" >&2
  exit 1
fi

cd "$(dirname "$0")/.."

PKGVER=$(sed -n 's/^pkgver=//p' aur/PKGBUILD)
PKGREL=$(sed -n 's/^pkgrel=//p' aur/PKGBUILD)
NAME="direnv-$PKGVER"
OUT="aur/$NAME.tar.gz"

# The package version and the embedded VERSION are one and the same: the
# clone tracks the upstream stable release, and stdlib's direnv_version()
# compares against it.
if ! grep -q "^VERSION = \"$PKGVER\"$" bin/direnv; then
  echo "error: VERSION in bin/direnv does not match pkgver=$PKGVER in aur/PKGBUILD" >&2
  exit 1
fi

# The MSYS2 package is an exact mirror: same pkgver and pkgrel (the release
# tag is v<pkgver>-<pkgrel>, so the source URL resolves to the same asset).
MSYS2_PKGVER=$(sed -n 's/^pkgver=//p' msys2/PKGBUILD)
MSYS2_PKGREL=$(sed -n 's/^pkgrel=//p' msys2/PKGBUILD)
if [ "$MSYS2_PKGVER" != "$PKGVER" ]; then
  echo "error: pkgver=$MSYS2_PKGVER in msys2/PKGBUILD does not match pkgver=$PKGVER in aur/PKGBUILD" >&2
  exit 1
fi
if [ "$MSYS2_PKGREL" != "$PKGREL" ]; then
  echo "error: pkgrel=$MSYS2_PKGREL in msys2/PKGBUILD does not match pkgrel=$PKGREL in aur/PKGBUILD" >&2
  exit 1
fi

# The vendored suite ships symlinks; the tarball must be identical to the one
# the release workflow builds on Linux. A checkout without them (for example
# copied from Windows with core.symlinks=false) produces a different tarball.
if [ "$(readlink tests/upstream/test/scenarios/symlink-dir/bar 2>/dev/null)" != foo ]; then
  echo "error: tests/upstream/test/scenarios/symlink-dir/bar is not a symlink" >&2
  echo "       recreate the checkout symlinks before building the tarball:" >&2
  echo "         git config core.symlinks true && git checkout -- tests/upstream/test" >&2
  exit 1
fi

# Files included in the source distribution: the runtime, the stdlib, the
# license, the man pages, the project and vendored upstream tests, and the
# runner used by check().
FILES=(bin/direnv stdlib.sh LICENSE man tests tools/run-upstream-tests.sh)

# Deterministic tarball: fixed metadata and gzip -n (no timestamp) so the
# sha256 is stable across rebuilds of the same tree. The mtime is the
# SOURCE_DATE_EPOCH of the packed files: the timestamp of the last commit
# that touched them, so the sha only changes when the content changes (not
# on every unrelated commit).
MTIME=$(git log -1 --format=%ct -- "${FILES[@]}")
if [ -z "$MTIME" ]; then
  echo "error: could not determine the packed files' last-commit timestamp" >&2
  exit 1
fi
# Stage the packed files under a directory named after the package. This keeps
# symlink targets intact: `tar --transform` would also rewrite the target of
# each symlink (for example scenarios/symlink-dir/bar -> foo).
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
mkdir "$STAGE/$NAME"
for path in "${FILES[@]}"; do
  mkdir -p "$STAGE/$NAME/$(dirname "$path")"
  cp -a "$path" "$STAGE/$NAME/$path"
done

tar -C "$STAGE" -cf - \
    --exclude='__pycache__' --exclude='*.pyc' \
    --exclude='.direnv' --exclude='.venv' \
    --sort=name \
    --owner=0 --group=0 --numeric-owner \
    --mtime="@$MTIME" \
    --mode='u+rwX,go+rX,go-w' \
    "$NAME" | gzip -n > "$OUT"

SUM=$(sha256sum "$OUT" | cut -d' ' -f1)
sed -i "s/^sha256sums=.*/sha256sums=('$SUM')/" aur/PKGBUILD msys2/PKGBUILD
echo "created $OUT (sha256: $SUM)"
