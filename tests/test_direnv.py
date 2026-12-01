"""Project tests for the direnv clone.

Run with:

    python -m unittest discover tests

or from an installed package:

    python -m unittest discover /usr/share/direnv/tests

The acceptance suite is still the upstream one (see AGENTS.md); these tests
cover what the upstream suite does not, in particular the JSON flow used by
the xonsh hook and the .env parser.
"""

from __future__ import annotations

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

if sys.platform == "cygwin":
    # MSYS2 copies the target when creating symlinks by default, which breaks
    # the symlink fixtures below (a copy keeps the target's mtime). Ask for
    # real Cygwin symlinks; the variable is ignored on Linux.
    os.environ.setdefault("MSYS", "winsymlinks:sys")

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
        raise RuntimeError(
            "no direnv executable found; set DIRENV_TEST_BIN or put direnv on PATH"
        )
    DIRENV = Path(_found)


def _module_candidates():
    """Where the implementation module (direnv_mod.py) can live.

    Mirrors the search of bin/direnv, the launcher: next to the executable,
    in the sibling lib/ of the checkout, or in the installed /usr/lib/direnv.
    """
    here = DIRENV.resolve().parent
    return [
        here / "direnv_mod.py",
        here.parent / "lib" / "direnv_mod.py",
        here.parent / "lib" / "direnv" / "direnv_mod.py",
    ]


def _module_path():
    for candidate in _module_candidates():
        if candidate.is_file():
            return candidate
    raise RuntimeError(
        "cannot locate direnv_mod.py next to "
        f"{DIRENV}; the implementation module must be installed with the launcher"
    )


DIRENV_MOD = _module_path()


def load_module():
    loader = importlib.machinery.SourceFileLoader("direnv_clone", str(DIRENV_MOD))
    spec = importlib.util.spec_from_loader("direnv_clone", loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    loader.exec_module(module)
    return module


direnv_module = load_module()


_XONSH_USABLE: bool | None = None


def _xonsh_usable() -> bool:
    """Report whether a working xonsh can be run.

    Presence on PATH is not enough: WSL may expose the Windows-side MSYS2
    install through its interop PATH, and that xonsh cannot run under the
    Linux python. Probe the interpreter once and cache the result.
    """
    global _XONSH_USABLE
    if _XONSH_USABLE is None:
        if shutil.which("xonsh") is None:
            _XONSH_USABLE = False
        else:
            try:
                probe = subprocess.run(
                    ["xonsh", "--no-rc", "-c", "print('direnv-probe')"],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                _XONSH_USABLE = (
                    probe.returncode == 0 and "direnv-probe" in probe.stdout
                )
            except (OSError, subprocess.TimeoutExpired):
                _XONSH_USABLE = False
    return _XONSH_USABLE


class DirenvTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="direnv-test-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.project = self.base / "project"
        self.project.mkdir()
        self.env = {
            "PATH": f"{DIRENV.resolve().parent}:{os.environ.get('PATH', '')}",
            "HOME": str(self.base / "home"),
            "XDG_CONFIG_HOME": str(self.base / "config"),
            "XDG_DATA_HOME": str(self.base / "data"),
            "XDG_CACHE_HOME": str(self.base / "cache"),
            "TERM": "dumb",
            "LANG": "C.UTF-8",
        }
        (self.base / "home").mkdir()

    def run_direnv(self, *args: str, cwd: Path | None = None, env: dict | None = None, check: bool = True):
        result = subprocess.run(
            [sys.executable, str(DIRENV), *args],
            cwd=str(cwd or self.project),
            env=env or self.env,
            capture_output=True,
            text=True,
        )
        if check and result.returncode != 0:
            self.fail(
                f"direnv {' '.join(args)} failed with {result.returncode}\n"
                f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
            )
        return result

    def export_json(self, env: dict, cwd: Path | None = None) -> dict:
        result = self.run_direnv("export", "json", cwd=cwd, env=env)
        data = json.loads(result.stdout or "{}")
        for key, value in data.items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        return data

    def allow(self, env: dict | None = None) -> None:
        self.run_direnv("allow", env=env)

    # ------------------------------------------------------------------
    # Basic commands
    # ------------------------------------------------------------------

    def test_version(self) -> None:
        result = self.run_direnv("version")
        self.assertEqual(result.stdout.strip(), "2.38.2")

    def test_launcher_uses_system_python(self) -> None:
        """A python3 earlier in PATH must not replace the interpreter.

        On MSYS2 that python3 is the native MinGW Python, which cannot read
        the msys mounts or keep POSIX path arguments; the absolute shebang
        keeps the msys Python and the shared .bashrc hook working from
        UCRT64/MINGW shells as well.
        """
        if os.name == "nt":
            self.skipTest("direct shebang execution needs a POSIX runtime")
        poison = self.base / "poison-bin"
        poison.mkdir()
        fake = poison / "python3"
        fake.write_text("#!/bin/sh\nexit 42\n", encoding="utf-8")
        fake.chmod(0o755)
        result = subprocess.run(
            [str(DIRENV), "version"],
            cwd=str(self.project),
            env=dict(self.env, PATH=str(poison)),
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "2.38.2")

    def test_hook_bash(self) -> None:
        result = self.run_direnv("hook", "bash")
        self.assertIn("_direnv_hook", result.stdout)
        self.assertIn("export bash", result.stdout)
        self.assertIn(str(DIRENV.resolve()), result.stdout)

    def test_hook_json_unsupported(self) -> None:
        result = self.run_direnv("hook", "json", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not supported", result.stderr)

    def test_hook_xonsh(self) -> None:
        result = self.run_direnv("hook", "xonsh")
        self.assertIn("_DIRENV_EXE", result.stdout)
        self.assertIn(str(DIRENV.resolve()), result.stdout)
        self.assertIn("events.on_chdir", result.stdout)
        self.assertIn("detype()", result.stdout)
        # The generated hook must be valid Python code.
        compile(result.stdout, "<hook>", "exec")

    def test_stdlib_replaces_path(self) -> None:
        result = self.run_direnv("stdlib")
        self.assertIn("__main__", result.stdout)
        self.assertIn(str(DIRENV.resolve()), result.stdout)
        self.assertNotIn('direnv="$(command -v direnv)"', result.stdout)

    # ------------------------------------------------------------------
    # Loading flow (the same one used by the xonsh hook)
    # ------------------------------------------------------------------

    def test_allow_export_reload_unload(self) -> None:
        envrc = self.project / ".envrc"
        envrc.write_text("export HELLO=world\n", encoding="utf-8")

        self.allow()

        data = self.export_json(self.env)
        self.assertEqual(self.env.get("HELLO"), "world")
        self.assertIn("DIRENV_DIFF", data)
        self.assertIn("DIRENV_WATCHES", data)

        # No changes should produce no diff.
        second = self.export_json(self.env)
        self.assertEqual(second, {})

        # Touching the .envrc (same content) must reload.
        future = time.time() + 5
        os.utime(envrc, (future, future))
        touched = self.export_json(self.env)
        self.assertIn("DIRENV_WATCHES", touched)
        self.assertEqual(self.env.get("HELLO"), "world")

        # Changing the content requires authorizing it again.
        envrc.write_text("export HELLO=goodbye\n", encoding="utf-8")
        future = time.time() + 10
        os.utime(envrc, (future, future))
        blocked = self.run_direnv("export", "json", env=self.env, check=False)
        self.assertNotEqual(blocked.returncode, 0)

        self.allow()
        self.export_json(self.env)
        self.assertEqual(self.env.get("HELLO"), "goodbye")

        # Leaving the project unloads the environment.
        self.export_json(self.env, cwd=self.base)
        self.assertNotIn("HELLO", self.env)

    def test_deny_unloads(self) -> None:
        (self.project / ".envrc").write_text("export HELLO=world\n", encoding="utf-8")
        self.allow()
        self.export_json(self.env)
        self.assertEqual(self.env.get("HELLO"), "world")

        self.run_direnv("deny")
        data = self.export_json(self.env)
        self.assertIsNone(data.get("HELLO"))
        self.assertNotIn("HELLO", self.env)

    def test_export_bash(self) -> None:
        (self.project / ".envrc").write_text("export HELLO=world\n", encoding="utf-8")
        self.allow()
        result = self.run_direnv("export", "bash")
        self.assertIn("export HELLO=$'world';", result.stdout)

    def test_export_pwsh(self) -> None:
        (self.project / ".envrc").write_text(
            "export HELLO=\"it's\"\n", encoding="utf-8"
        )
        self.allow()
        result = self.run_direnv("export", "pwsh")
        self.assertIn("${env:HELLO}='it''s';", result.stdout)

    def test_hook_pwsh(self) -> None:
        result = self.run_direnv("hook", "pwsh")
        self.assertIn("minimum required version 7.2", result.stdout)
        self.assertIn("export pwsh", result.stdout)
        self.assertNotIn("{{.PwshSelfPath}}", result.stdout)

    def test_export_gha(self) -> None:
        (self.project / ".envrc").write_text("export HELLO=world\n", encoding="utf-8")
        self.allow()
        result = self.run_direnv("export", "gha")
        self.assertRegex(
            result.stdout, r"HELLO<<ghadelimiter_[0-9a-f]{32}\nworld\n"
        )

    def test_export_vim(self) -> None:
        (self.project / ".envrc").write_text("export HELLO=world\n", encoding="utf-8")
        self.allow()
        result = self.run_direnv("export", "vim")
        self.assertIn('call setenv("HELLO","world")\n', result.stdout)

    def test_hook_vim_is_not_supported(self) -> None:
        result = self.run_direnv("hook", "vim", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("direnv.vim plugin", result.stderr)

    def test_export_murex(self) -> None:
        (self.project / ".envrc").write_text("export HELLO=world\n", encoding="utf-8")
        self.allow()
        result = self.run_direnv("export", "murex")
        self.assertIn('"HELLO":"world"', result.stdout)
        self.assertTrue(result.stdout.endswith("}\n"))

    def test_export_systemd(self) -> None:
        (self.project / ".envrc").write_text("export HELLO=world\n", encoding="utf-8")
        self.allow()
        result = self.run_direnv("export", "systemd")
        self.assertIn("HELLO=world\n", result.stdout)

    def test_hook_murex(self) -> None:
        result = self.run_direnv("hook", "murex")
        self.assertIn("event: onPrompt direnv_hook=before", result.stdout)
        self.assertIn("export murex", result.stdout)
        self.assertNotIn("{{.SelfPath}}", result.stdout)

    def test_hook_systemd_is_not_supported(self) -> None:
        result = self.run_direnv("hook", "systemd", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not supported", result.stderr)

    def test_export_without_envrc_does_not_start_bash(self) -> None:
        """The no-.envrc, no-state fast path must not spawn bash.

        That early return is what keeps the common cd close to the
        interpreter startup floor (see the benchmarks in BASELINE.md).
        """
        real_bash = shutil.which("bash")
        self.assertIsNotNone(real_bash)
        marker = self.base / "bash-ran"
        wrapper = self.base / "bash-wrapper"
        wrapper.write_text(
            "#!/bin/sh\n"
            'printf "ran\\n" >> "$DIRENV_TEST_BASH_MARKER"\n'
            f'exec "{real_bash}" "$@"\n',
            encoding="utf-8",
        )
        wrapper.chmod(0o755)
        env = dict(self.env)
        env["DIRENV_BASH"] = str(wrapper)
        env["DIRENV_TEST_BASH_MARKER"] = str(marker)

        result = self.run_direnv("export", "json", env=env)
        self.assertEqual(result.stdout, "")
        self.assertFalse(marker.exists(), "export started bash without a .envrc")

        # Positive control: with an authorized .envrc the wrapper runs, so the
        # assertion above is not vacuous.
        (self.project / ".envrc").write_text("export FASTPATH=1\n", encoding="utf-8")
        self.allow()
        data = self.export_json(env)
        self.assertEqual(data.get("FASTPATH"), "1")
        self.assertTrue(marker.exists())

    def test_disable(self) -> None:
        (self.project / ".envrc").write_text("export HELLO=world\n", encoding="utf-8")
        self.allow()
        env = dict(self.env)
        env["DIRENV_DISABLE"] = "1"
        result = self.run_direnv("export", "json", env=env)
        self.assertEqual(result.stdout, "")

    # ------------------------------------------------------------------
    # direnv edit
    # ------------------------------------------------------------------

    def fake_editor(self, body: str) -> Path:
        editor = self.base / "editor.sh"
        editor.write_text("#!/bin/sh\n" + body, encoding="utf-8")
        editor.chmod(0o755)
        return editor

    def age_file(self, path: Path) -> None:
        old = time.time() - 60
        os.utime(path, (old, old))

    def test_edit_allows_after_change(self) -> None:
        envrc = self.project / ".envrc"
        envrc.write_text("export EDIT_RESULT=before\n", encoding="utf-8")
        self.age_file(envrc)
        editor = self.fake_editor('printf "export EDIT_RESULT=after\\n" > "$1"\n')
        env = dict(self.env, EDITOR=str(editor))

        result = self.run_direnv("edit", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(envrc.read_text(encoding="utf-8"), "export EDIT_RESULT=after\n")

        data = self.export_json(dict(env))
        self.assertEqual(data.get("EDIT_RESULT"), "after")

    def test_edit_editor_failure_does_not_allow(self) -> None:
        envrc = self.project / ".envrc"
        envrc.write_text("export EDIT_RESULT=before\n", encoding="utf-8")
        self.age_file(envrc)
        editor = self.fake_editor("exit 1\n")
        env = dict(self.env, EDITOR=str(editor))

        result = self.run_direnv("edit", env=env, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("direnv: error", result.stderr)
        digest = direnv_module.file_hash(str(envrc))
        allow_file = Path(self.env["XDG_DATA_HOME"]) / "direnv" / "allow" / digest
        self.assertFalse(allow_file.exists())

    def test_edit_directory_argument(self) -> None:
        editor = self.fake_editor('printf "export EDIT_NEW=1\\n" > "$1"\n')
        env = dict(self.env, EDITOR=str(editor))

        result = self.run_direnv("edit", str(self.project), env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        envrc = self.project / ".envrc"
        self.assertEqual(envrc.read_text(encoding="utf-8"), "export EDIT_NEW=1\n")
        data = self.export_json(dict(env))
        self.assertEqual(data.get("EDIT_NEW"), "1")

    def test_edit_falls_back_to_default_editor(self) -> None:
        bin_dir = self.base / "bin"
        bin_dir.mkdir()
        nano = bin_dir / "nano"
        nano.write_text(
            '#!/bin/sh\nprintf "export EDIT_FALLBACK=1\\n" > "$1"\n',
            encoding="utf-8",
        )
        nano.chmod(0o755)
        (bin_dir / "bash").symlink_to(shutil.which("bash"))
        (bin_dir / "python3").symlink_to(sys.executable)
        env = dict(self.env)
        env.pop("EDITOR", None)
        env["PATH"] = str(bin_dir)

        result = self.run_direnv("edit", ".", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = self.export_json(dict(env))
        self.assertEqual(data.get("EDIT_FALLBACK"), "1")

    # ------------------------------------------------------------------
    # .env parser and utilities
    # ------------------------------------------------------------------

    def test_dotenv(self) -> None:
        (self.project / ".env").write_text(
            "A=uno\n"
            "export B='dos palabras'\n"
            "C=\"tres\\ncuatro\"\n"
            "D=$A-mas\n"
            "E=${NO_EXISTE:-defecto}\n",
            encoding="utf-8",
        )
        result = self.run_direnv("dotenv", "json")
        parsed = json.loads(result.stdout)
        self.assertEqual(parsed["A"], "uno")
        self.assertEqual(parsed["B"], "dos palabras")
        self.assertEqual(parsed["C"], "tres\ncuatro")
        self.assertEqual(parsed["D"], "uno-mas")
        self.assertEqual(parsed["E"], "defecto")

    def test_dump_apply_dump(self) -> None:
        dump_file = self.base / "dump"
        env = dict(self.env)
        env["FOO"] = "bar"
        env["DIRENV_DUMP_FILE_PATH"] = str(dump_file)
        self.run_direnv("dump", env=env)
        self.assertTrue(dump_file.exists())

        result = self.run_direnv("apply_dump", str(dump_file), env={**self.env, "FOO": "old"})
        self.assertIn("export FOO=$'bar';", result.stdout)

    def test_bash_escape(self) -> None:
        escape = direnv_module.bash_escape
        self.assertEqual(escape(""), "''")
        self.assertEqual(escape("SIMPLE"), "SIMPLE")
        self.assertEqual(escape("simple"), "$'simple'")
        self.assertEqual(escape("dos palabras"), "$'dos palabras'")
        self.assertEqual(escape("a'b"), "$'a\\'b'")
        self.assertEqual(escape("linea\nnueva"), "$'linea\\nnueva'")

    def test_check_required_security(self) -> None:
        (self.project / ".envrc").write_text("require_allowed ../secreto\n", encoding="utf-8")
        self.allow()
        result = self.run_direnv("check-required", "bash", str(self.project / ".envrc"), "../secreto")
        self.assertIn("path must not contain", result.stdout)
        self.assertIn("exit 1;", result.stdout)

    def test_requires_file_approval(self) -> None:
        (self.project / "config.toml").write_text("valor = 1\n", encoding="utf-8")
        (self.project / ".envrc").write_text(
            "require_allowed config.toml\nexport OK=1\n",
            encoding="utf-8",
        )
        self.allow()
        self.export_json(self.env)
        self.assertNotIn("OK", self.env)
        self.assertEqual(self.env.get("DIRENV_REQUIRED"), "config.toml")

        # The second allow approves the required file.
        self.allow(env=self.env)
        self.export_json(self.env)
        self.assertEqual(self.env.get("OK"), "1")
        self.assertNotIn("DIRENV_REQUIRED", self.env)

    @unittest.skipUnless(_xonsh_usable(), "a working xonsh is not installed")
    def test_xonsh_hook_integration(self) -> None:
        """Real integration test through the generated hook (issue #15/#13)."""
        (self.project / ".envrc").write_text("export XHELLO=world\n", encoding="utf-8")
        self.allow()

        hook_file = self.base / "direnv-hook.py"
        hook_file.write_text(self.run_direnv("hook", "xonsh").stdout, encoding="utf-8")

        script = self.base / "flow.xsh"
        script.write_text(
            "from xonsh.built_ins import XSH\n"
            f"execx(open(r'{hook_file}').read())\n"
            f'cd "{self.project}"\n'
            'print("LOADED=" + str(XSH.env.get("XHELLO", "unset")))\n'
            f'cd "{self.base}"\n'
            'print("UNLOADED=" + str(XSH.env.get("XHELLO", "unset")))\n',
            encoding="utf-8",
        )

        result = subprocess.run(
            ["xonsh", "--no-rc", str(script)],
            cwd=str(self.project),
            env=self.env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("LOADED=world", result.stdout)
        self.assertIn("UNLOADED=unset", result.stdout)

    # ------------------------------------------------------------------
    # exec, status, and prune beyond upstream coverage (issue #12)
    # ------------------------------------------------------------------

    def test_exec_loads_the_environment(self) -> None:
        (self.project / ".envrc").write_text("export EXECVAR=loaded\n", encoding="utf-8")
        self.allow()
        result = self.run_direnv(
            "exec", str(self.project), "bash", "-c", "echo $EXECVAR"
        )
        self.assertEqual(result.stdout.strip(), "loaded")

    def test_exec_with_a_command_file(self) -> None:
        (self.project / ".envrc").write_text("export EXECVAR=file\n", encoding="utf-8")
        self.allow()
        script = self.project / "run.sh"
        script.write_text("#!/bin/bash\necho \"$EXECVAR\"\n", encoding="utf-8")
        script.chmod(0o755)
        result = self.run_direnv("exec", str(script))
        self.assertEqual(result.stdout.strip(), "file")

    def test_exec_refuses_unauthorized_envrc(self) -> None:
        (self.project / ".envrc").write_text("export EXECVAR=blocked\n", encoding="utf-8")
        result = self.run_direnv(
            "exec", str(self.project), "bash", "-c", "echo hi", check=False
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("blocked", result.stderr)

    def test_exec_missing_command(self) -> None:
        result = self.run_direnv(
            "exec", str(self.project), "definitely-not-a-command", check=False
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not found", result.stderr)

    def test_status_text(self) -> None:
        result = self.run_direnv("status")
        self.assertIn("direnv exec path", result.stdout)
        self.assertIn("DIRENV_CONFIG", result.stdout)
        self.assertIn("No .envrc or .env loaded", result.stdout)
        self.assertIn("No .envrc or .env found", result.stdout)

    def test_status_after_loading(self) -> None:
        (self.project / ".envrc").write_text("export STATUSVAR=1\n", encoding="utf-8")
        self.allow()
        self.export_json(self.env)
        result = self.run_direnv("status", env=self.env)
        self.assertIn("Loaded RC path", result.stdout)
        self.assertIn("RC allowed 0", result.stdout)
        self.assertIn(str(self.project / ".envrc"), result.stdout)

    def test_status_json(self) -> None:
        (self.project / ".envrc").write_text("export STATUSVAR=1\n", encoding="utf-8")
        self.allow()
        self.export_json(self.env)
        result = self.run_direnv("status", "--json", env=self.env)
        data = json.loads(result.stdout)
        self.assertEqual(
            data["config"]["ConfigDir"],
            str(Path(self.env["XDG_CONFIG_HOME"]) / "direnv"),
        )
        self.assertEqual(
            data["state"]["loadedRC"]["path"], str(self.project / ".envrc")
        )
        self.assertEqual(data["state"]["loadedRC"]["allowed"], 0)
        self.assertEqual(data["state"]["foundRC"]["allowed"], 0)

    def test_prune_keeps_valid_allow_records(self) -> None:
        (self.project / ".envrc").write_text("export PRUNE=keep\n", encoding="utf-8")
        self.allow()
        digest = direnv_module.file_hash(str(self.project / ".envrc"))
        allow_file = Path(self.env["XDG_DATA_HOME"]) / "direnv" / "allow" / digest
        self.assertTrue(allow_file.exists())
        self.run_direnv("prune")
        self.assertTrue(allow_file.exists())

    def test_prune_removes_records_for_missing_files(self) -> None:
        (self.project / ".envrc").write_text("export PRUNE=1\n", encoding="utf-8")
        self.allow()
        digest = direnv_module.file_hash(str(self.project / ".envrc"))
        allow_file = Path(self.env["XDG_DATA_HOME"]) / "direnv" / "allow" / digest
        os.remove(self.project / ".envrc")
        self.run_direnv("prune")
        self.assertFalse(allow_file.exists())

    def test_prune_removes_orphan_allowed_required_dirs(self) -> None:
        (self.project / ".envrc").write_text("export PRUNE=1\n", encoding="utf-8")
        self.allow()
        required_root = Path(self.env["XDG_DATA_HOME"]) / "direnv" / "allowed-required"
        orphan = required_root / "deadbeef"
        orphan.mkdir(parents=True)
        self.run_direnv("prune")
        self.assertFalse(orphan.exists())

    def test_prune_removes_stale_allowed_required_files(self) -> None:
        (self.project / ".envrc").write_text("export PRUNE=1\n", encoding="utf-8")
        self.allow()
        path_hash = direnv_module.path_hash(str(self.project / ".envrc"))
        stale_dir = (
            Path(self.env["XDG_DATA_HOME"]) / "direnv" / "allowed-required" / path_hash
        )
        stale_dir.mkdir(parents=True)
        (stale_dir / "deadbeef").write_text("whatever\n", encoding="utf-8")
        self.run_direnv("prune")
        self.assertFalse((stale_dir / "deadbeef").exists())
        self.assertTrue(stale_dir.exists())


class PwshShellTest(unittest.TestCase):
    """`export pwsh` mirrors upstream internal/cmd/shell_pwsh.go."""

    def setUp(self) -> None:
        self.shell = direnv_module.PWSH

    def test_values_use_verbatim_strings(self) -> None:
        out = self.shell.export({"PLAIN": "a'b", "EMPTY": "", "DOLLAR": "$HOME `x"})
        self.assertEqual(
            out,
            "${env:PLAIN}='a''b';${env:EMPTY}='';${env:DOLLAR}='$HOME `x';",
        )

    def test_keys_map_unusable_characters(self) -> None:
        out = self.shell.export({"A*B": "x", "A{B}": "y", "A-B": "z"})
        self.assertEqual(
            out,
            "${env:A\\x2aB}='x';${env:A`{B`}}='y';${env:A-B}='z';",
        )

    def test_unsets_come_first_and_use_literal_path(self) -> None:
        out = self.shell.export({"KEEP": "1", "DROP": None})
        self.assertEqual(out, "Remove-Item -LiteralPath 'env:/DROP';${env:KEEP}='1';")

    def test_unset_doubles_quotes(self) -> None:
        self.assertEqual(
            self.shell.export({"A'B": None}),
            "Remove-Item -LiteralPath 'env:/A''B';",
        )

    def test_empty_keys_are_skipped(self) -> None:
        self.assertEqual(self.shell.export({"": "x"}), "")
        self.assertEqual(self.shell.export({"": None}), "")

    def test_dump_reuses_the_export_form(self) -> None:
        self.assertEqual(self.shell.dump({"FOO": "bar"}), "${env:FOO}='bar';")

    def test_hook_requires_powershell_7_2(self) -> None:
        hook = self.shell.hook()
        self.assertIn("minimum required version 7.2", hook)
        self.assertIn("{{.PwshSelfPath}}", hook)


class GhaShellTest(unittest.TestCase):
    """`export gha` mirrors upstream internal/cmd/shell_gha.go."""

    _BLOCK = re.compile(
        r"([A-Za-z_][A-Za-z0-9_]*)<<(ghadelimiter_[0-9a-f]{32})\n(.*?)\n\2\n",
        re.S,
    )

    def setUp(self) -> None:
        self.shell = direnv_module.GHA

    def parse(self, out: str) -> dict[str, str]:
        values = {}
        position = 0
        for match in self._BLOCK.finditer(out):
            self.assertEqual(match.start(), position, f"unexpected text in {out!r}")
            values[match.group(1)] = match.group(3)
            position = match.end()
        self.assertEqual(position, len(out), f"unexpected trailing text in {out!r}")
        return values

    def test_multiline_values_round_trip(self) -> None:
        out = self.shell.export({"FOO": "line1\nline2", "BAR": "plain"})
        self.assertEqual(self.parse(out), {"FOO": "line1\nline2", "BAR": "plain"})

    def test_each_export_uses_a_fresh_delimiter(self) -> None:
        first = self.parse(self.shell.export({"FOO": "x"}))
        second = self.parse(self.shell.export({"FOO": "x"}))
        self.assertEqual(first, second)
        self.assertNotEqual(
            self._BLOCK.search(self.shell.export({"FOO": "x"})).group(2),
            self._BLOCK.search(self.shell.export({"FOO": "x"})).group(2),
        )

    def test_removals_are_a_no_op(self) -> None:
        self.assertEqual(self.shell.export({"DROP": None}), "")

    def test_invalid_keys_are_skipped_with_a_warning(self) -> None:
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            out = self.shell.export({"A-B": "x", "GOOD": "y"})
        self.assertEqual(self.parse(out), {"GOOD": "y"})
        self.assertIn(
            "Skipping invalid environment variable key: A-B", stderr.getvalue()
        )

    def test_dump_lists_every_variable(self) -> None:
        out = self.shell.dump({"A": "1", "B": "2\n3"})
        self.assertEqual(self.parse(out), {"A": "1", "B": "2\n3"})

    def test_hook_is_not_supported(self) -> None:
        with self.assertRaises(direnv_module.DirenvError) as raised:
            self.shell.hook()
        self.assertIn("Hook not implemented", str(raised.exception))


class VimShellTest(unittest.TestCase):
    """`export vim` mirrors upstream internal/cmd/shell_vim.go."""

    def setUp(self) -> None:
        self.shell = direnv_module.VIM

    def test_export_emits_setenv_calls(self) -> None:
        self.assertEqual(
            self.shell.export({"FOO": "bar"}),
            'call setenv("FOO","bar")\n',
        )

    def test_values_use_double_quoted_strings(self) -> None:
        # Fixed escaping (direnv/direnv#1676): single quotes are literal, a
        # double quote is backslash-escaped, a newline becomes the \n
        # sequence (a NUL in the Vim string that setenv exports as a real
        # LF), and a backslash is doubled.
        self.assertEqual(
            self.shell.export(
                {"FOO": "it's", "BAR": "a\nb", "DQ": 'a"b', "BS": "a\\b"}
            ),
            'call setenv("FOO","it\'s")\n'
            'call setenv("BAR","a\\nb")\n'
            'call setenv("DQ","a\\"b")\n'
            'call setenv("BS","a\\\\b")\n',
        )

    def test_unsets_use_v_null(self) -> None:
        self.assertEqual(
            self.shell.export({"DROP": None}),
            'call setenv("DROP",v:null)\n',
        )

    def test_dump_lists_every_variable(self) -> None:
        self.assertEqual(
            self.shell.dump({"A": "1", "B": "x'y"}),
            'call setenv("A","1")\ncall setenv("B","x\'y")\n',
        )

    def test_hook_points_at_the_plugin(self) -> None:
        with self.assertRaises(direnv_module.DirenvError) as raised:
            self.shell.hook()
        self.assertIn("direnv.vim plugin", str(raised.exception))


class MurexShellTest(unittest.TestCase):
    """`export murex` mirrors upstream internal/cmd/shell_murex.go."""

    def setUp(self) -> None:
        self.shell = direnv_module.MUREX

    def test_export_is_compact_sorted_json_with_removals(self) -> None:
        out = self.shell.export({"B": "2", "A": "1", "DROP": None})
        self.assertEqual(out, '{"A":"1","B":"2","DROP":null}\n')

    def test_export_escapes_html_characters_like_go(self) -> None:
        self.assertEqual(
            self.shell.export({"X": "a<b&c>d"}),
            '{"X":"a\\u003cb\\u0026c\\u003ed"}\n',
        )

    def test_utf8_stays_literal(self) -> None:
        self.assertEqual(self.shell.dump({"X": "café"}), '{"X":"café"}\n')

    def test_dump_matches_the_export_form(self) -> None:
        self.assertEqual(self.shell.dump({"FOO": "bar"}), '{"FOO":"bar"}\n')

    def test_hook_parses_and_applies_the_diff(self) -> None:
        hook = self.shell.hook()
        self.assertIn("event: onPrompt direnv_hook=before", hook)
        self.assertIn('formap key value', hook)
        self.assertIn('!export "$key"', hook)
        self.assertIn("{{.SelfPath}}", hook)


class SystemdShellTest(unittest.TestCase):
    """`export systemd` mirrors upstream internal/cmd/shell_systemd.go."""

    def setUp(self) -> None:
        self.shell = direnv_module.SYSTEMD

    def test_export_matches_the_upstream_table(self) -> None:
        # Port of TestExport_ok in upstream shell_systemd_test.go.
        env = {
            "Key": " just a Value",
            "Ex1": "'single quotes ' works like that'",
            "Ex2": "however, you can't use quotes inline",
            "Ex3": 'double quotes " are doing the "same" way',
            "Ex4": "quotes allows escapes: \\n \\x",
            "Ex5": 'quotes are doing trick for chars: ", \\, $',
            "Ex6": "naked values allows escapes: \\a, \\b, \\c",
            "Ex7": "and even \\$, and even at the beginning",
            "Ex8": "\\x all the rest",
            "Ex9": "in naked values backslash \\allows splitting values",
            "Ex10": "quotes\\nallow multi lines",
            "Ex11": "'with single quotes around it and '' single quotes in it '''",
            "Ex12": '"with quotes around it and quotes "" in "" it"',
        }
        expected = {
            "Key": " just a Value",
            "Ex1": "\"'single quotes ' works like that'\"",
            "Ex2": "\"however, you can't use quotes inline\"",
            "Ex3": '"double quotes \\" are doing the \\"same\\" way"',
            "Ex4": '"quotes allows escapes: \\n \\x"',
            "Ex5": '"quotes are doing trick for chars: \\", \\, $"',
            "Ex6": '"naked values allows escapes: \\a, \\b, \\c"',
            "Ex7": '"and even \\$, and even at the beginning"',
            "Ex8": '"\\x all the rest"',
            "Ex9": '"in naked values backslash \\allows splitting values"',
            "Ex10": '"quotes\\nallow multi lines"',
            "Ex11": "\"'with single quotes around it and '' single quotes in it '''\"",
            "Ex12": '"with quotes around it and quotes \\"\\" in \\"\\" it"',
        }
        out = self.shell.export(env)
        for key, expected_value in expected.items():
            self.assertIn(f"{key}={expected_value}\n", out)

    def test_removals_are_skipped(self) -> None:
        self.assertEqual(self.shell.export({"DROP": None, "KEEP": "1"}), "KEEP=1\n")

    def test_dump_matches_the_export_form(self) -> None:
        self.assertEqual(self.shell.dump({"FOO": "bar"}), "FOO=bar\n")

    def test_hook_is_not_supported(self) -> None:
        with self.assertRaises(direnv_module.DirenvError) as raised:
            self.shell.hook()
        self.assertEqual(str(raised.exception), "this feature is not supported")


if __name__ == "__main__":
    unittest.main()
