"""The Stdlib cache fallback creates private files without following symlinks."""

from __future__ import annotations

import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_direnv  # noqa: F401 - configures the path to the implementation package

from direnv.runtime.stdlib import stdlib_file


class _Config:
    def __init__(self, cache_dir: str) -> None:
        self.cache_dir = cache_dir


class StdlibCacheFallbackTest(unittest.TestCase):
    def _unusable_cache(self, base: Path) -> tuple[_Config, Path]:
        cache = base / "cache"
        cache.write_text("not a directory", encoding="utf-8")
        tmpdir = base / "tmp"
        tmpdir.mkdir()
        patcher = patch.dict(os.environ, {"TMPDIR": str(tmpdir)})
        patcher.start()
        self.addCleanup(patcher.stop)
        return _Config(str(cache)), tmpdir

    def test_fallback_creates_unique_private_files(self) -> None:
        with tempfile.TemporaryDirectory(prefix="direnv-stdlib-") as scratch:
            config, _ = self._unusable_cache(Path(scratch))
            first, first_temp = stdlib_file(config, "stdlib.sh", "echo one\n")
            second, second_temp = stdlib_file(config, "stdlib.sh", "echo two\n")
            self.assertTrue(first_temp)
            self.assertTrue(second_temp)
            self.assertNotEqual(first, second)
            for path, text in ((first, "echo one\n"), (second, "echo two\n")):
                self.assertEqual(Path(path).read_text(encoding="utf-8"), text)
                mode = stat.S_IMODE(os.stat(path).st_mode)
                # MSYS2 mounts with `noacl`, where open/chmod only toggle the
                # Windows read-only attribute: a writable file is always 0o644
                # and 0o600 cannot be represented. Assert the portable part
                # (no group/world write bits) everywhere and the exact mode
                # on platforms that support it. O_EXCL/O_NOFOLLOW creation is
                # covered by the other test.
                self.assertEqual(mode & 0o022, 0)
                if sys.platform != "cygwin":
                    self.assertEqual(mode, 0o600)

    def test_fallback_does_not_follow_a_symlink(self) -> None:
        with tempfile.TemporaryDirectory(prefix="direnv-stdlib-") as scratch:
            config, tmpdir = self._unusable_cache(Path(scratch))
            victim = tmpdir / "victim.sh"
            victim.write_text("echo SAFE\n", encoding="utf-8")
            # O_EXCL is the primary guard here; O_NOFOLLOW is defence in depth.
            # This test pins the observable property (the victim is never
            # overwritten), not which flag rejected the path.
            target = tmpdir / f"direnv-stdlib.sh-{os.getpid()}-000000000000"
            target.symlink_to(victim)
            with (
                patch("direnv.runtime.stdlib.os.urandom", return_value=b"\0" * 6),
                self.assertRaises(OSError),
            ):
                stdlib_file(config, "stdlib.sh", "echo PWNED\n")
            self.assertEqual(victim.read_text(encoding="utf-8"), "echo SAFE\n")
