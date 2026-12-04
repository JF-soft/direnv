"""CLI-level tests for the POSIX runtime.

The highest seam is the export command: it exercises interpreter selection,
library lookup, evaluation and the environment dump in one path. Scenarios
are skipped when Dash is not installed.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_direnv import DIRENV


@unittest.skipIf(shutil.which("dash") is None, "dash is not installed")
class PosixRuntimeTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="direnv-posix-test-")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.project = self.base / "project"
        self.project.mkdir()
        (self.base / "home").mkdir()
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.base / "home"),
            "XDG_CONFIG_HOME": str(self.base / "config"),
            "XDG_DATA_HOME": str(self.base / "data"),
            "XDG_CACHE_HOME": str(self.base / "cache"),
            "TERM": "dumb",
            "LANG": "C.UTF-8",
            "DIRENV_RUNTIME": "posix",
            "DIRENV_POSIX_SH": shutil.which("dash") or "",
        }
        previous_cwd = os.getcwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous_cwd)

    def run_direnv(self, *args: str, check: bool = True):
        result = subprocess.run(
            [sys.executable, str(DIRENV), *args],
            cwd=str(self.project),
            env=self.env,
            capture_output=True,
            text=True,
        )
        if check and result.returncode != 0:
            self.fail(
                f"direnv {' '.join(args)} failed with {result.returncode}\n"
                f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
            )
        return result

    def allow(self) -> None:
        self.run_direnv("allow")

    def test_export_with_posix_runtime(self) -> None:
        (self.project / ".envrc").write_text("export POSIX_VAR=from-dash\n", encoding="utf-8")
        self.allow()

        result = self.run_direnv("export", "json")

        self.assertEqual(json.loads(result.stdout).get("POSIX_VAR"), "from-dash")

    def test_missing_interpreter_has_no_fallback(self) -> None:
        (self.project / ".envrc").write_text("export POSIX_VAR=from-dash\n", encoding="utf-8")
        self.allow()
        self.env["DIRENV_POSIX_SH"] = str(self.base / "missing-dash")

        result = self.run_direnv("export", "json", check=False)

        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("POSIX_VAR", result.stdout)
