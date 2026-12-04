"""Cross-runtime contract scenarios for the first POSIX Stdlib subset.

Each scenario runs through the export CLI with the Bash runtime and with the
POSIX runtime, then compares only the observable values the contract defines.
State keys are not compared: their encoding differs by design.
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

ROOT = Path(__file__).resolve().parent.parent
DIRENV = ROOT / "bin" / "direnv"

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
]


class PosixContractTest(unittest.TestCase):
    def run_case(self, runtime: str, scenario: dict) -> dict[str, str]:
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
            env["DIRENV_POSIX_SH"] = shutil.which("dash") or ""

        for relative, content in scenario["files"].items():
            path = (base / relative) if relative.startswith("config/") else (project / relative)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

        def run(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
            result = subprocess.run(
                [sys.executable, str(DIRENV), *args],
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
        return json.loads(result.stdout or "{}"), result.stderr

    def test_contract_scenarios_are_equivalent(self) -> None:
        runtimes = ["bash"]
        if shutil.which("dash") is not None:
            runtimes.append("posix")
        for scenario in SCENARIOS:
            for runtime in runtimes:
                with self.subTest(scenario=scenario["name"], runtime=runtime):
                    data, stderr = self.run_case(runtime, scenario)
                    for key, value in scenario.get("exact", {}).items():
                        self.assertEqual(data.get(key), value)
                    for key, fragment in scenario.get("contains", {}).items():
                        self.assertIn(fragment, data.get(key, ""))
                    for key, fragment in scenario.get("not_contains", {}).items():
                        self.assertNotIn(fragment, data.get(key, ""))
                    for fragment in scenario.get("stderr_contains", []):
                        self.assertIn(fragment, stderr)
