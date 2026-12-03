from __future__ import annotations

from ..core.constants import (
    CLEAR_COLOR,
    DEFAULT_LOG_FORMAT,
    DIRENV_BASH,
    DIRENV_CONFIG,
    DIRENV_DEBUG,
    DIRENV_DIFF,
    DIRENV_DIR,
    DIRENV_DISABLE,
    DIRENV_DUMP_FILE_PATH,
    DIRENV_FILE,
    DIRENV_LOG_FORMAT,
    DIRENV_REQUIRED,
    DIRENV_WATCHES,
    ERROR_COLOR,
)
from ..core.errors import CheckFailed, DirenvError
from ..core.watches import FileTimes
from ..core.environment import (
    EnvDiff,
    build_env_diff,
    clean_context,
    env_is_true,
    gzenv_marshal,
    gzenv_unmarshal,
    to_go_env,
)
from ..shells.registry import detect_shell, get_shell, supported_shell_list
import os
import sys


def cmd_current(env: dict[str, str], args: list[str]) -> None:
    if len(args) < 2:
        raise DirenvError("missing PATH argument")
    watches = FileTimes()
    watch_string = env.get(DIRENV_WATCHES)
    if watch_string:
        watches = FileTimes.unmarshal(watch_string)
    watches.check_one(args[1])


def cmd_dump(env: dict[str, str], args: list[str]) -> None:
    target = args[1] if len(args) > 1 else "gzenv"
    if len(args) > 2:
        file_path = args[2]
    else:
        file_path = os.environ.get(DIRENV_DUMP_FILE_PATH, "")

    writer = sys.stdout
    close_writer = False
    if file_path:
        if file_path.isdigit():
            writer = os.fdopen(int(file_path), "w", encoding="utf-8", closefd=False)
        else:
            writer = open(file_path, "w", encoding="utf-8")
            close_writer = True

    try:
        shell = detect_shell(target)
        if shell is None:
            raise DirenvError(f"unknown target shell '{target}'")
        writer.write(shell.dump(env) + "\n")
        writer.flush()
    finally:
        if close_writer:
            writer.close()


def cmd_apply_dump(env: dict[str, str], args: list[str]) -> None:
    if len(args) < 2:
        raise DirenvError("not enough arguments")
    if len(args) > 2:
        raise DirenvError("too many arguments")
    with open(args[1], "r", encoding="utf-8") as fh:
        dumped = fh.read()
    dumped_env = gzenv_unmarshal(dumped)
    if not isinstance(dumped_env, dict):
        raise DirenvError("invalid dump")
    diff = build_env_diff(env, {str(k): str(v) for k, v in dumped_env.items()})
    print(diff.to_shell(get_shell("bash")))


def cmd_show_dump(env: dict[str, str], args: list[str]) -> None:
    import json

    if len(args) < 2:
        raise DirenvError("missing DUMP argument")
    obj = gzenv_unmarshal(args[1])
    print(json.dumps(obj, indent=2, sort_keys=True))
