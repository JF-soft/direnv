"""The core reaches the evaluator through the Runtime contract.

This keeps the Phase 0 seam demonstrable: an evaluator that satisfies the
contract can be injected without changing the export path, and the default
is still the traditional Bash runtime.
"""

from __future__ import annotations

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from direnv.commands.export import cmd_export
from direnv.core.authorization import ALLOWED, NOT_ALLOWED, RC
from direnv.core.constants import DIRENV_RUNTIME
from test_direnv import REPO_DIRENV
from test_direnv import direnv_module as dm

try:
    from posix_shell import posix_sh
except ImportError:  # python -m unittest tests.test_runtime_seam
    from tests.posix_shell import posix_sh


class FakeRuntime:
    """Minimal evaluator that records its call and returns a marked env."""

    identifier = "fake"
    library_version = "test"

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, str]]] = []

    def load(self, rc, previous_env: dict[str, str]):
        self.calls.append((rc.path, dict(previous_env)))
        result = dict(previous_env)
        result["FROM_FAKE_RUNTIME"] = "yes"
        return result, None


class RuntimeSeamTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="direnv-seam-test-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.project = self.base / "project"
        self.project.mkdir()
        (self.project / ".envrc").write_text("export REAL_BASH=never\n", encoding="utf-8")
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.base / "home"),
            "XDG_CONFIG_HOME": str(self.base / "config"),
            "XDG_DATA_HOME": str(self.base / "data"),
            "XDG_CACHE_HOME": str(self.base / "cache"),
            "TERM": "dumb",
            "LANG": "C.UTF-8",
        }
        (self.base / "home").mkdir()
        previous_cwd = os.getcwd()
        os.chdir(self.project)
        self.addCleanup(os.chdir, previous_cwd)

    def allow(self, config=None) -> None:
        config = config or dm.Config(self.env)
        RC.from_path(str(self.project / ".envrc"), config).allow()

    def test_export_runs_through_the_injected_runtime(self) -> None:
        config = dm.Config(self.env)
        fake = FakeRuntime()
        config.runtime = fake
        self.allow(config)

        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            cmd_export(dict(self.env), ["export", "bash"], config)

        self.assertEqual(len(fake.calls), 1)
        self.assertEqual(fake.calls[0][0], str(self.project / ".envrc"))
        self.assertIn(dm.DIRENV_WATCHES, fake.calls[0][1])
        self.assertIn("FROM_FAKE_RUNTIME", out.getvalue())
        self.assertNotIn("REAL_BASH", out.getvalue())

    def test_core_seeds_watches_and_records_context(self) -> None:
        config = dm.Config(self.env)
        fake = FakeRuntime()
        config.runtime = fake
        self.allow(config)
        rc_path = str(self.project / ".envrc")

        new_env, err = config.env_from_rc(rc_path, dict(self.env))

        self.assertIsNone(err)
        self.assertIn(dm.DIRENV_WATCHES, fake.calls[0][1])
        self.assertEqual(new_env[dm.DIRENV_WATCHES], fake.calls[0][1][dm.DIRENV_WATCHES])
        self.assertEqual(new_env[dm.DIRENV_DIR], "-" + str(self.project))
        self.assertEqual(new_env[dm.DIRENV_FILE], rc_path)
        self.assertIn(dm.DIRENV_DIFF, new_env)

    def test_not_allowed_rc_is_decided_by_the_core(self) -> None:
        config = dm.Config(self.env)
        fake = FakeRuntime()
        config.runtime = fake

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(dm.DirenvError) as raised:
                cmd_export(dict(self.env), ["export", "bash"], config)

        self.assertEqual(fake.calls, [])
        self.assertIn("blocked", str(raised.exception))

    def test_denied_rc_is_decided_by_the_core(self) -> None:
        rc = RC.from_path(str(self.project / ".envrc"), dm.Config(self.env))
        rc.deny()
        config = dm.Config(self.env)
        fake = FakeRuntime()
        config.runtime = fake

        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            cmd_export(dict(self.env), ["export", "bash"], config)

        self.assertEqual(fake.calls, [])

    def test_allow_records_the_runtime_identity(self) -> None:
        self.allow()
        rc = RC.from_path(str(self.project / ".envrc"), dm.Config(self.env))

        self.assertEqual(rc.allowed(), ALLOWED)
        lines = Path(rc.allow_path).read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], str(self.project / ".envrc"))
        self.assertTrue(lines[1].startswith("runtime=bash:"))

    def test_authorization_is_runtime_specific(self) -> None:
        fake_config = dm.Config(self.env)
        fake_config.runtime = FakeRuntime()
        self.allow(fake_config)

        fake_rc = RC.from_path(str(self.project / ".envrc"), fake_config)
        bash_rc = RC.from_path(str(self.project / ".envrc"), dm.Config(self.env))

        self.assertEqual(fake_rc.allowed(), ALLOWED)
        self.assertEqual(bash_rc.allowed(), NOT_ALLOWED)

    def test_legacy_allow_is_bash_only(self) -> None:
        rc = RC.from_path(str(self.project / ".envrc"), dm.Config(self.env))
        Path(rc.allow_path).parent.mkdir(parents=True, exist_ok=True)
        Path(rc.allow_path).write_text(str(self.project / ".envrc") + "\n", encoding="utf-8")

        self.assertEqual(rc.allowed(), ALLOWED)
        fake_config = dm.Config(self.env)
        fake_config.runtime = FakeRuntime()
        fake_rc = RC.from_path(str(self.project / ".envrc"), fake_config)
        self.assertEqual(fake_rc.allowed(), NOT_ALLOWED)

    def test_default_runtime_is_bash(self) -> None:
        config = dm.Config(self.env)
        self.assertEqual(config.runtime_name, "bash")
        self.assertEqual(config.runtime.identifier, "bash")

    def test_explicit_bash_selection(self) -> None:
        env = dict(self.env)
        env[DIRENV_RUNTIME] = "bash"
        config = dm.Config(env)

        self.assertEqual(config.runtime_name, "bash")
        self.assertEqual(config.runtime.identifier, "bash")

    def test_posix_runtime_resolves(self) -> None:
        env = dict(self.env)
        env[DIRENV_RUNTIME] = "posix"
        config = dm.Config(env)

        self.assertEqual(config.runtime.identifier, "posix")

    def test_unknown_runtime_is_rejected(self) -> None:
        env = dict(self.env)
        env[DIRENV_RUNTIME] = "bogus"
        config = dm.Config(env)

        with self.assertRaises(dm.DirenvError):
            _ = config.runtime

    @staticmethod
    def _copy_program_tree(base: Path) -> Path:
        tree = base / "tree"
        tree.mkdir()
        source = Path(__file__).resolve().parent.parent
        for relative in ("bin", "lib", "stdlib.sh", "stdlib_overlay.sh", "stdlib_posix.sh"):
            path = source / relative
            target = tree / relative
            if path.is_dir():
                shutil.copytree(
                    path, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
                )
            else:
                shutil.copy2(path, target)
        return tree

    def test_changing_overlay_invalidates_authorization(self) -> None:
        """A differently worded overlay is a new Runtime identity."""
        temp = tempfile.TemporaryDirectory(prefix="direnv-overlay-")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        tree = self._copy_program_tree(base)

        project = base / "project"
        project.mkdir()
        (project / ".envrc").write_text("export AFTER=1\n", encoding="utf-8")
        binary = tree / "bin" / "direnv"

        def run(*args: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, str(binary), *args],
                cwd=str(project),
                env=self.env,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(run("allow").returncode, 0)
        self.assertIn('"AFTER": "1"', run("export", "json").stdout)

        overlay = tree / "stdlib_overlay.sh"
        overlay.write_text(overlay.read_text() + "\n# changed policy\n", encoding="utf-8")
        after = run("export", "json")
        self.assertNotIn('"AFTER"', after.stdout)
        self.assertIn("blocked", after.stderr)

    def test_changing_posix_stdlib_invalidates_authorization(self) -> None:
        """The POSIX Runtime identity covers its own Stdlib."""
        shell = posix_sh()
        if not shell:
            self.skipTest("no POSIX sh is installed")
        temp = tempfile.TemporaryDirectory(prefix="direnv-posix-identity-")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        tree = self._copy_program_tree(base)
        project = base / "project"
        project.mkdir()
        (project / ".envrc").write_text("export AFTER=1\n", encoding="utf-8")
        env = dict(self.env)
        env["DIRENV_RUNTIME"] = "posix"
        env["DIRENV_POSIX_SH"] = shell
        binary = tree / "bin" / "direnv"

        def run(*args: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, str(binary), *args],
                cwd=str(project),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(run("allow").returncode, 0)
        self.assertIn('"AFTER": "1"', run("export", "json").stdout)

        library = tree / "stdlib_posix.sh"
        library.write_text(library.read_text() + "\n# changed helper\n", encoding="utf-8")
        after = run("export", "json")
        self.assertNotIn('"AFTER"', after.stdout)
        self.assertIn("blocked", after.stderr)

    def test_evaluation_does_not_import_tempfile_or_shutil(self) -> None:
        """A first load works with both import names blocked on sys.path."""
        temp = tempfile.TemporaryDirectory(prefix="direnv-imports-")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        project = base / "project"
        project.mkdir()
        (project / ".envrc").write_text("export AFTER=1\n", encoding="utf-8")
        blocked = base / "blocked"
        blocked.mkdir()
        for name in ("tempfile", "shutil"):
            (blocked / (name + ".py")).write_text(
                f'raise ImportError("{name} is not allowed during evaluation")\n',
                encoding="utf-8",
            )
        env = dict(self.env)
        env["PYTHONPATH"] = str(blocked)

        def run(*args: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, "-S", str(REPO_DIRENV), *args],
                cwd=str(project),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(run("allow").returncode, 0)
        result = run("export", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"AFTER": "1"', result.stdout)
