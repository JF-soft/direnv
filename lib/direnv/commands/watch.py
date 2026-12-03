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
from ..shells.registry import detect_shell, get_shell, supported_shell_list
import os
import stat
import sys


def cmd_watch(env: dict[str, str], args: list[str]) -> None:
    if len(args) < 2:
        raise DirenvError("a path is required to add to the list of watches")
    shell_name = args[1] if len(args) >= 2 else "bash"
    shell = detect_shell(shell_name)
    if shell is None:
        raise DirenvError(f"unknown target shell '{shell_name}'")

    watches = FileTimes()
    watch_string = env.get(DIRENV_WATCHES)
    if watch_string:
        watches = FileTimes.unmarshal(watch_string)

    for path in args[2:]:
        watches.update(path)

    sys.stdout.write(shell.export({DIRENV_WATCHES: watches.marshal()}))


def cmd_watch_dir(env: dict[str, str], args: list[str]) -> None:
    if len(args) < 3:
        raise DirenvError("a directory is required to add to the list of watches")
    shell = detect_shell(args[1])
    if shell is None:
        raise DirenvError(f"unknown target shell '{args[1]}'")
    directory = args[2]
    if not os.path.exists(directory):
        raise DirenvError(f"dir '{directory}' does not exist")

    watches = FileTimes()
    watch_string = env.get(DIRENV_WATCHES)
    if watch_string:
        watches = FileTimes.unmarshal(watch_string)

    def walk(path: str) -> None:
        st = os.lstat(path)
        watches.new_time(path, int(st.st_mtime), True)
        if stat.S_ISDIR(st.st_mode):
            try:
                entries = sorted(os.listdir(path))
            except OSError:
                return
            for name in entries:
                walk(os.path.join(path, name))

    try:
        walk(directory)
    except OSError as exc:
        raise DirenvError(f"failed to recursively watch dir '{directory}': {exc}") from exc

    sys.stdout.write(shell.export({DIRENV_WATCHES: watches.marshal()}))


def cmd_watch_list(env: dict[str, str], args: list[str]) -> None:
    shell_name = args[1] if len(args) >= 2 else "bash"
    shell = detect_shell(shell_name)
    if shell is None:
        raise DirenvError(f"unknown target shell '{shell_name}'")

    watches = FileTimes()
    watch_string = env.get(DIRENV_WATCHES)
    if watch_string:
        watches = FileTimes.unmarshal(watch_string)

    for index, line in enumerate(sys.stdin, start=1):
        line = line.rstrip("\n")
        if not line:
            continue
        parts = line.split(" ", 1)
        if len(parts) != 2:
            raise DirenvError(f"line {index}: expected to contain two elements")
        try:
            mtime = int(parts[0])
        except ValueError as exc:
            raise DirenvError(f"line {index}: {exc}") from exc
        watches.new_time(parts[1], mtime, True)

    sys.stdout.write(shell.export({DIRENV_WATCHES: watches.marshal()}))


def cmd_watch_print(env: dict[str, str], args: list[str]) -> None:
    watches = FileTimes()
    watch_string = env.get(DIRENV_WATCHES)
    separator = "\0" if len(args) > 1 and args[1] == "--null" else "\n"
    if watch_string:
        watches = FileTimes.unmarshal(watch_string)
    for item in watches.list:
        sys.stdout.write(item.path + separator)
