"""Target-driven ``direnv apply_dump`` (Phase 2, Ticket 1).

``direnv apply_dump FILE`` must keep emitting Bash statements, while
``direnv apply_dump FILE posix`` emits POSIX-safe statements through the
hidden posix adapter. Each output is evaluated by its matching interpreter
and the resulting variables are compared.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    from posix_shell import posix_sh
except ImportError:  # python -m unittest tests.test_apply_dump_posix
    from tests.posix_shell import posix_sh

ROOT = Path(__file__).resolve().parent.parent
REPO_DIRENV = ROOT / "bin" / "direnv"

# Locate the executable to test: the repository checkout when the tests run
# from the source tree, or the installed `direnv` from PATH when the tests run
# from the package (/usr/share/direnv/tests). DIRENV_TEST_BIN overrides both.
if os.environ.get("DIRENV_TEST_BIN"):
    DIRENV = Path(os.environ["DIRENV_TEST_BIN"])
elif REPO_DIRENV.exists():
    DIRENV = REPO_DIRENV
else:
    _found = shutil.which("direnv")
    if _found is None:
        raise RuntimeError("no direnv executable found; set DIRENV_TEST_BIN or put direnv on PATH")
    DIRENV = Path(_found)

SPACED = "hello world"
MULTILINE = "line1\nline2"
REMOVE_ME = "still-here"


class ApplyDumpTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="direnv-apply-dump-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.env = {
            "PATH": f"{DIRENV.resolve().parent}:{os.environ.get('PATH', '')}",
            "HOME": str(self.base / "home"),
            "XDG_CONFIG_HOME": str(self.base / "config"),
            "XDG_DATA_HOME": str(self.base / "data"),
            "XDG_CACHE_HOME": str(self.base / "cache"),
            "TERM": "dumb",
            "LANG": "C.UTF-8",
        }

    def run_direnv(self, *args: str, env: dict | None = None):
        return subprocess.run(
            [sys.executable, str(DIRENV), *args],
            cwd=str(self.base),
            env=self.env if env is None else env,
            capture_output=True,
            text=True,
            check=False,
        )

    def make_dump(self) -> Path:
        """Write a gzenv dump holding SPACED and MULTILINE, but not REMOVE_ME."""
        dump_env = dict(self.env, SPACED=SPACED, MULTILINE=MULTILINE)
        result = self.run_direnv("dump", env=dump_env)
        self.assertEqual(result.returncode, 0, result.stderr)
        path = self.base / "env.dump"
        path.write_text(result.stdout, encoding="utf-8")
        return path

    def apply_dump(self, path: Path, *target: str):
        # REMOVE_ME is present here but absent from the dump, so the diff
        # must unset it.
        env = dict(self.env, REMOVE_ME=REMOVE_ME)
        return self.run_direnv("apply_dump", str(path), *target, env=env)

    def eval_and_capture(self, interpreter: str, script: str) -> None:
        """Evaluate the statements, then record the resulting variables.

        Each value goes to its own file so multi-line values survive without
        delimiter parsing. REMOVE_ME starts set in the evaluating env;
        removed.out records whether the unset statement actually removed it.
        """
        probe = (
            'printf \'%s\' "$SPACED" > spaced.out\n'
            'printf \'%s\' "$MULTILINE" > multiline.out\n'
            'if [ -n "${REMOVE_ME+x}" ]; then printf set > removed.out; '
            "else printf unset > removed.out; fi\n"
        )
        env = dict(self.env, REMOVE_ME=REMOVE_ME)
        result = subprocess.run(
            [interpreter, "-c", script + "\n" + probe],
            cwd=str(self.base),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def assert_applied(self) -> None:
        self.assertEqual((self.base / "spaced.out").read_text(encoding="utf-8"), SPACED)
        self.assertEqual((self.base / "multiline.out").read_text(encoding="utf-8"), MULTILINE)
        self.assertEqual((self.base / "removed.out").read_text(encoding="utf-8"), "unset")

    # ------------------------------------------------------------------
    # The default Bash target (one-argument calls are unchanged)
    # ------------------------------------------------------------------

    def test_one_arg_bash_output_unchanged(self) -> None:
        path = self.make_dump()
        result = self.apply_dump(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        # bash_escape renders a value with a newline as $'...\n...'
        # (lib/direnv/runtime/bash.py); the default target must keep it.
        self.assertIn("$'line1\\nline2'", result.stdout)
        self.eval_and_capture("bash", result.stdout)
        self.assert_applied()

    # ------------------------------------------------------------------
    # The posix target
    # ------------------------------------------------------------------

    def test_posix_target_evaluates_under_posix_sh(self) -> None:
        interpreter = posix_sh()
        if not interpreter:
            self.skipTest("no POSIX sh is installed")
        path = self.make_dump()
        result = self.apply_dump(path, "posix")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.eval_and_capture(interpreter, result.stdout)
        self.assert_applied()

    def test_unknown_target_rejected(self) -> None:
        path = self.make_dump()
        result = self.apply_dump(path, "no-such-shell")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown target shell 'no-such-shell'", result.stderr)

    def test_too_many_arguments_rejected(self) -> None:
        path = self.make_dump()
        result = self.apply_dump(path, "bash", "extra")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("too many arguments", result.stderr)


if __name__ == "__main__":
    unittest.main()
