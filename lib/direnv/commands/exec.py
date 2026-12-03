from __future__ import annotations

from ..core.configuration import Config
from ..core.errors import CheckFailed, DirenvError
from ..core.environment import (
    EnvDiff,
    build_env_diff,
    clean_context,
    env_is_true,
    gzenv_marshal,
    gzenv_unmarshal,
    to_go_env,
)
from ..core.paths import (
    file_exists,
    file_hash,
    find_env_up,
    is_executable,
    look_path,
    path_hash,
)
import os
import stat


def cmd_exec(env: dict[str, str], args: list[str], config: Config) -> None:
    if len(args) < 2:
        raise DirenvError("missing DIR and COMMAND arguments")

    rc_path = os.path.normpath(args[1])
    try:
        st = os.stat(rc_path)
    except OSError as exc:
        raise DirenvError(str(exc)) from exc

    if stat.S_ISDIR(st.st_mode):
        if len(args) < 3:
            raise DirenvError("missing COMMAND argument")
        command = args[2]
        command_args = args[2:]
    else:
        command = rc_path
        rc_path = os.path.dirname(rc_path)
        command_args = args[1:]

    previous_env = config.revert(env)
    clean_context(previous_env)

    to_load = find_env_up(rc_path, config.load_dotenv)
    if to_load:
        new_env, err = config.env_from_rc(to_load, previous_env)
        if err is not None:
            raise err
    else:
        new_env = previous_env

    command_path = look_path(command, new_env.get("PATH", ""))
    if command_path is None:
        raise DirenvError(f"command '{command}' not found on PATH '{new_env.get('PATH', '')}'")

    os.execve(command_path, command_args, to_go_env(new_env))
