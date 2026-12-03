from __future__ import annotations

EDITORS = [
    ["editor"],
    ["subl", "-w"],
    ["mate", "-w"],
    ["open", "-t", "-W"],
    ["nano"],
    ["vim"],
    ["emacs"],
]

from ..core.errors import CheckFailed, DirenvError
from ..core.configuration import Config
from ..core.watches import FileTimes
from ..runtime.bash import bash_escape, stdlib_file, stdlib_text
from ..core.authorization import (
    ALLOWED,
    ALLOW_STATUS_NUMBER,
    DENIED,
    NOT_ALLOWED,
    NOT_ALLOWED_MESSAGE,
    find_rc,
)
from ..core.logging import log_debug, log_error, log_status
from ..core.paths import (
    file_exists,
    file_hash,
    find_env_up,
    is_executable,
    look_path,
    path_hash,
)
import os


def cmd_edit(env: dict[str, str], args: list[str], config: Config) -> None:
    found = config.find_rc()
    times = found.times if found is not None else None

    if len(args) > 1:
        rc_path = args[1]
        if os.path.isdir(rc_path):
            rc_path = os.path.join(rc_path, ".envrc")
    else:
        if found is None:
            raise DirenvError(
                ".envrc or .env not found. Use `direnv edit .` to create a new .envrc in the current directory"
            )
        rc_path = found.path

    editor = env.get("EDITOR", "")
    if not editor:
        log_error(config, "$EDITOR not found.")
        editor = detect_editor(env.get("PATH", ""))
        if not editor:
            raise DirenvError("could not find a default editor in the PATH")

    run = f"{editor} {bash_escape(rc_path)}"
    import subprocess

    result = subprocess.run([config.bash_path, "-c", run], stdin=None, stdout=None, stderr=None)
    if result.returncode != 0:
        raise DirenvError(f"editor exited with status {result.returncode}")

    found = find_rc(rc_path, config)
    if found is not None and (times is None or _times_changed(times)):
        found.allow()


def _times_changed(times: FileTimes) -> bool:
    try:
        times.check()
        return False
    except (CheckFailed, OSError):
        return True


def detect_editor(pathenv: str) -> str:
    for editor in EDITORS:
        if look_path(editor[0], pathenv):
            return " ".join(editor)
    return ""
