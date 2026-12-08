"""Cross-runtime contract scenarios for the first POSIX Stdlib subset.

Each scenario runs through the export CLI with the Bash runtime and with the
POSIX runtime, then compares only the observable values the contract defines.
State keys are not compared: their encoding differs by design.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    from posix_shell import posix_sh
except ImportError:  # python -m unittest tests.test_posix_contract
    from tests.posix_shell import posix_sh

ROOT = Path(__file__).resolve().parent.parent
DIRENV = ROOT / "bin" / "direnv"


def write_fetch_fixture(project: Path) -> tuple[str, str]:
    """Write a local fixture and return its file:// URL and sha256 integrity.

    The URL and hash are computed from the current temp dir on every call: the
    contract runs each scenario once per runtime, in a different temp dir. No
    network access is involved; fetchurl reads the file:// URL from disk.
    """
    content = b"export FETCHED=ok\n"
    fixture = project / "fetched.sh"
    fixture.write_bytes(content)
    url = fixture.as_uri()
    integrity = "sha256-" + base64.b64encode(hashlib.sha256(content).digest()).decode("ascii")
    return url, integrity


def setup_fetchurl(project: Path, base: Path) -> None:
    url, integrity = write_fetch_fixture(project)
    (project / ".envrc").write_text(
        f'CAS=$(fetchurl "{url}" "{integrity}")\n'
        'export CAS_PATH="$CAS"\n'
        'export FETCHED_CONTENT="$(cat "$CAS")"\n',
        encoding="utf-8",
    )


def setup_source_url(project: Path, base: Path) -> None:
    url, integrity = write_fetch_fixture(project)
    (project / ".envrc").write_text(
        f'source_url "{url}" "{integrity}"\nexport AFTER=1\n',
        encoding="utf-8",
    )


SCENARIOS = [
    {
        "name": "variables",
        "files": {".envrc": "export A=1\nexport B='two words'\n"},
        "exact": {"A": "1", "B": "two words"},
    },
    {
        "name": "watch_file",
        "files": {
            "extra.txt": "watched\n",
            ".envrc": "watch_file extra.txt\nexport WATCHED=1\n",
        },
        "exact": {"WATCHED": "1"},
    },
    {
        "name": "source_env",
        "files": {
            "child.envrc": "export SOURCED=child\n",
            ".envrc": "source_env child.envrc\nexport AFTER=1\n",
        },
        "exact": {"SOURCED": "child", "AFTER": "1"},
    },
    {
        "name": "dotenv",
        "files": {
            ".env": "DOTENV=from-dotenv\n",
            ".envrc": "dotenv\nexport AFTER=1\n",
        },
        "exact": {"DOTENV": "from-dotenv", "AFTER": "1"},
    },
    {
        "name": "path_add",
        "files": {
            "bin/.keep": "",
            ".envrc": "path_add MY_PATH bin\nexport RESULT=$MY_PATH\n",
        },
        "contains": {"RESULT": "bin"},
    },
    {
        "name": "source_up_if_exists",
        "files": {".envrc": "source_up_if_exists\nexport AFTER=1\n"},
        "exact": {"AFTER": "1"},
    },
    {
        "name": "user_extensions",
        "files": {
            "config/direnv/direnvrc": "export FROM_RC=rc\n",
            "config/direnv/lib/foo.sh": "export FROM_LIB=lib\n",
            ".envrc": "export A=1\n",
        },
        "exact": {"FROM_RC": "rc", "FROM_LIB": "lib", "A": "1"},
    },
    {
        "name": "env_vars_required",
        "files": {".envrc": "export KEEP=1\nenv_vars_required KEEP MISSING\n"},
        "exact": {"KEEP": "1"},
        "stderr_contains": ["env var MISSING is required"],
        "fails": True,
    },
    {
        "name": "path_rm",
        "files": {
            "bin/.keep": "",
            "skip/.keep": "",
            ".envrc": (
                "path_add MY_PATH bin skip\n"
                "export RESULT=$MY_PATH\n"
                "path_rm MY_PATH '*skip*'\n"
                "export RESULT2=$MY_PATH\n"
            ),
        },
        "contains": {"RESULT": "skip", "RESULT2": "bin"},
        "not_contains": {"RESULT2": "skip"},
    },
    {
        "name": "require_allowed",
        "files": {
            "secret.txt": "secret\n",
            ".envrc": "require_allowed secret.txt\nexport REQUIRED=ok\n",
        },
        "exact": {"REQUIRED": "ok"},
        "required": ["secret.txt"],
    },
    {
        "name": "multiline_value",
        "files": {".envrc": "export MULTI='first\nsecond'\nexport AFTER=1\n"},
        "exact": {"MULTI": "first\nsecond", "AFTER": "1"},
    },
    {
        "name": "non_shell_identifier_key",
        "files": {".envrc": "export AFTER=1\n"},
        "extra_env": {"ProgramFiles(x86)": "kept"},
        "exact": {"AFTER": "1"},
        "not_removed": ["ProgramFiles(x86)"],
    },
    {
        "name": "watch_dir_recursive",
        "files": {
            "sub/one.txt": "one\n",
            "sub/deep/two.txt": "two\n",
            ".envrc": "watch_dir sub\nexport AFTER=1\n",
        },
        "exact": {"AFTER": "1"},
        "watched_paths": ["sub", "sub/one.txt", "sub/deep", "sub/deep/two.txt"],
    },
    {
        "name": "direnv_apply_dump",
        "files": {
            ".envrc": "FOO=bar direnv dump > env.dump\ndirenv_apply_dump env.dump\nexport RESULT=$FOO\n",
        },
        "path_prepend": [str(ROOT / "bin")],
        "exact": {"RESULT": "bar"},
    },
    {
        "name": "direnv_load_child_env",
        "files": {
            ".envrc": (
                "direnv_load bash -c 'export CHILD=1; unset REMOVE_ME; direnv dump'\n"
                "export AFTER=1\n"
            ),
        },
        "extra_env": {"REMOVE_ME": "remove-me"},
        "path_prepend": [str(ROOT / "bin")],
        "exact": {"CHILD": "1", "AFTER": "1"},
        "removed": ["REMOVE_ME"],
    },
    {
        "name": "direnv_load_restores_watches",
        "files": {
            "extra.txt": "watched\n",
            ".envrc": (
                "watch_file extra.txt\n"
                "direnv_load bash -c 'unset DIRENV_WATCHES; direnv dump'\n"
                "export AFTER=1\n"
            ),
        },
        "path_prepend": [str(ROOT / "bin")],
        "exact": {"AFTER": "1"},
        "watched_paths": ["extra.txt"],
    },
    {
        "name": "fetchurl",
        "files": {},
        "setup": setup_fetchurl,
        "path_prepend": [str(ROOT / "bin")],
        "exact": {"FETCHED_CONTENT": "export FETCHED=ok"},
        "contains": {"CAS_PATH": "cas"},
    },
    {
        "name": "source_url",
        "files": {},
        "setup": setup_source_url,
        "path_prepend": [str(ROOT / "bin")],
        "exact": {"FETCHED": "ok", "AFTER": "1"},
    },
    {
        "name": "source_url_missing_args",
        "files": {
            ".envrc": 'source_url\nsource_url "file:///nonexistent"\nexport AFTER=1\n',
        },
        "path_prepend": [str(ROOT / "bin")],
        "fails": True,
        "stderr_contains": [
            "source_url: <url> argument missing",
            "source_url: <integrity-hash> argument missing",
        ],
    },
]


class PosixContractTest(unittest.TestCase):
    def run_case(self, runtime: str, scenario: dict) -> tuple[dict[str, str], str, list[str] | None]:
        temp = tempfile.TemporaryDirectory(prefix="direnv-contract-")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        project = base / "project"
        project.mkdir()
        home = base / "home"
        home.mkdir()
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(base / "config"),
            "XDG_DATA_HOME": str(base / "data"),
            "XDG_CACHE_HOME": str(base / "cache"),
            "TERM": "dumb",
            "LANG": "C.UTF-8",
            "DIRENV_RUNTIME": runtime,
        }
        if runtime == "posix":
            env["DIRENV_POSIX_SH"] = posix_sh()
        env.update(scenario.get("extra_env", {}))
        if scenario.get("path_prepend"):
            env["PATH"] = os.pathsep.join([*scenario["path_prepend"], env["PATH"]])

        for relative, content in scenario["files"].items():
            path = (base / relative) if relative.startswith("config/") else (project / relative)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        if "setup" in scenario:
            scenario["setup"](project, base)

        def run(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
            result = subprocess.run(
                [sys.executable, str(DIRENV), *args],
                check=False,
                cwd=str(project),
                env=env,
                capture_output=True,
                text=True,
            )
            if check and result.returncode != 0:
                self.fail(
                    f"{runtime} {scenario['name']}: direnv {' '.join(args)} "
                    f"failed with {result.returncode}\nstderr:\n{result.stderr}"
                )
            return result

        check = not scenario.get("fails", False)
        run("allow")
        if scenario.get("required"):
            first = json.loads(run("export", "json", check=check).stdout or "{}")
            for key, value in first.items():
                if key.startswith("DIRENV_") and value is not None:
                    env[key] = value
            run("allow")
        result = run("export", "json", check=check)
        data = json.loads(result.stdout or "{}")

        watched: list[str] | None = None
        if scenario.get("watched_paths") is not None:
            child_env = dict(env)
            for key, value in data.items():
                if key.startswith("DIRENV_") and value is not None:
                    child_env[key] = value
            printed = subprocess.run(
                [sys.executable, str(DIRENV), "watch-print", "--null"],
                check=False,
                cwd=str(project),
                env=child_env,
                capture_output=True,
                text=True,
            )
            if printed.returncode != 0:
                self.fail(f"watch-print failed: {printed.stderr}")
            watched = [
                os.path.relpath(path, str(project))
                for path in printed.stdout.split("\0")
                if path
            ]
        return data, result.stderr, watched

    def test_contract_scenarios_are_equivalent(self) -> None:
        runtimes = ["bash"]
        if posix_sh():
            runtimes.append("posix")
        for scenario in SCENARIOS:
            for runtime in runtimes:
                with self.subTest(scenario=scenario["name"], runtime=runtime):
                    data, stderr, watched = self.run_case(runtime, scenario)
                    for key, value in scenario.get("exact", {}).items():
                        self.assertEqual(data.get(key), value)
                    for key, fragment in scenario.get("contains", {}).items():
                        self.assertIn(fragment, data.get(key, ""))
                    for key, fragment in scenario.get("not_contains", {}).items():
                        self.assertNotIn(fragment, data.get(key, ""))
                    for key in scenario.get("not_removed", []):
                        # An unchanged key is absent from the Diff; a removed
                        # one appears in the JSON export with a null value.
                        self.assertNotIn(key, data, f"{runtime}: {key} was removed")
                    for key in scenario.get("removed", []):
                        # A removed key appears in the JSON export with a null value.
                        self.assertIn(key, data, f"{runtime}: {key} absent from the diff")
                        self.assertIsNone(data[key], f"{runtime}: {key} was not removed")
                    for fragment in scenario.get("stderr_contains", []):
                        self.assertIn(fragment, stderr)
                    if scenario.get("watched_paths") is not None:
                        self.assertTrue(
                            set(scenario["watched_paths"]).issubset(set(watched or [])),
                            f"{runtime}: {scenario['name']} watched {watched!r}",
                        )

    def test_evaluation_does_not_spawn_watch_or_dump_commands(self) -> None:
        """Watch registration and the dump use files, not CLI subprocesses."""
        runtimes = ["bash"]
        if posix_sh():
            runtimes.append("posix")
        for runtime in runtimes:
            with self.subTest(runtime=runtime):
                temp = tempfile.TemporaryDirectory(prefix="direnv-no-child-")
                self.addCleanup(temp.cleanup)
                base = Path(temp.name)
                project = base / "project"
                project.mkdir()
                home = base / "home"
                home.mkdir()
                (project / "extra.txt").write_text("watched\n", encoding="utf-8")
                (project / "sub").mkdir()
                (project / "sub" / "one.txt").write_text("one\n", encoding="utf-8")
                (project / ".envrc").write_text(
                    "watch_file extra.txt\nwatch_dir sub\nexport AFTER=1\n", encoding="utf-8"
                )
                log = base / "calls.log"
                log.touch()
                wrapper = base / "direnv-wrapper"
                wrapper.write_text(
                    "#!/bin/sh\n"
                    'printf "%s\\n" "$*" >>"$PROTO_TEST_LOG"\n'
                    'exec "$PROTO_TEST_REAL" "$@"\n',
                    encoding="utf-8",
                )
                wrapper.chmod(0o755)
                env = {
                    "PATH": os.environ.get("PATH", ""),
                    "HOME": str(home),
                    "XDG_CONFIG_HOME": str(base / "config"),
                    "XDG_DATA_HOME": str(base / "data"),
                    "XDG_CACHE_HOME": str(base / "cache"),
                    "TERM": "dumb",
                    "LANG": "C.UTF-8",
                    "DIRENV_RUNTIME": runtime,
                    "DIRENV_EXE_PATH": str(wrapper),
                    "PROTO_TEST_LOG": str(log),
                    "PROTO_TEST_REAL": str(DIRENV),
                }
                if runtime == "posix":
                    env["DIRENV_POSIX_SH"] = posix_sh()

                def run(
                    *args: str,
                    _project: Path = project,
                    _env: dict[str, str] = env,
                ) -> subprocess.CompletedProcess[str]:
                    result = subprocess.run(
                        [sys.executable, str(DIRENV), *args],
                        check=False,
                        cwd=str(_project),
                        env=_env,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    return result

                run("allow")
                run("export", "json")
                calls = [line.split()[0] for line in log.read_text().splitlines() if line]
                self.assertFalse(
                    [call for call in calls if call in {"watch", "watch-dir", "dump"}],
                    f"{runtime}: spawned {calls!r}",
                )
