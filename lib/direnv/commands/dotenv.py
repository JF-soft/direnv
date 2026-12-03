from __future__ import annotations

from .dotenv_parser import dotenv_parse

from ..core.errors import CheckFailed, DirenvError
from ..shells.registry import detect_shell, get_shell, supported_shell_list
import os


def cmd_dotenv(env: dict[str, str], args: list[str]) -> None:
    if len(args) > 1:
        shell = detect_shell(args[1])
        if shell is None:
            raise DirenvError(f"unknown target shell '{args[1]}'")
    else:
        shell = get_shell("bash")

    target = args[2] if len(args) > 2 else ""
    if not target:
        target = ".env"

    with open(target, "rb") as fh:
        data = fh.read()

    absolute = os.path.abspath(target)
    os.environ["PWD"] = os.path.dirname(absolute)

    parsed = dotenv_parse(data.decode("utf-8", "surrogateescape"))
    print(shell.export(parsed))
