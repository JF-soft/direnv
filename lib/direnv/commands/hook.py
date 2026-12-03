from __future__ import annotations

from ..core.configuration import Config
from ..core.errors import CheckFailed, DirenvError
from ..runtime.bash import bash_escape, stdlib_file, stdlib_text
from ..shells.registry import detect_shell, get_shell, supported_shell_list
import sys


def cmd_hook(env: dict[str, str], args: list[str], config: Config) -> None:
    import json

    target = args[1] if len(args) > 1 else ""
    shell = detect_shell(target)
    if shell is None:
        raise DirenvError(f"unknown target shell '{target}'")
    hook = shell.hook()
    hook = hook.replace("{{.BashSelfPath}}", bash_escape(config.self_path))
    hook = hook.replace("{{.PwshSelfPath}}", config.self_path.replace("'", "''"))
    hook = hook.replace("{{.PySelfPath}}", json.dumps(config.self_path))
    hook = hook.replace("{{.SelfPath}}", config.self_path)
    sys.stdout.write(hook)


def cmd_stdlib(env: dict[str, str], args: list[str], config: Config) -> None:
    text = stdlib_text().replace('"$(command -v direnv)"', bash_escape(config.self_path), 1)
    print(text)
