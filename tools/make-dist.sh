#!/usr/bin/env bash
# Build the source tarball consumed by aur/PKGBUILD.
#
# The AUR package must build from a source tarball, not from a working tree.
# Until the project is published (GitHub release / PyPI), this script creates
# the tarball next to the PKGBUILD and refreshes its sha256sum. Run it as the
# first step of every packaging iteration:
#
#     tools/make-dist.sh
#     (cd aur && makepkg -si)
#
# When a release is published, aur/PKGBUILD switches `source` to the release
# URL and this script keeps working as a local source snapshot.
set -euo pipefail

cd "$(dirname "$0")/.."

PKGVER=$(sed -n 's/^pkgver=//p' aur/PKGBUILD)
NAME="direnv-$PKGVER"
OUT="aur/$NAME.tar.gz"

# The package version and the embedded VERSION are one and the same: the
# clone tracks the upstream stable release, and stdlib's direnv_version()
# compares against it.
if ! grep -q "^VERSION = \"$PKGVER\"$" bin/direnv; then
  echo "error: VERSION in bin/direnv does not match pkgver=$PKGVER in aur/PKGBUILD" >&2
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
sed -i "s/^sha256sums=.*/sha256sums=('$SUM')/" aur/PKGBUILD
echo "created $OUT (sha256: $SUM)"
