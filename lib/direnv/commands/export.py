from __future__ import annotations

from ..core.errors import CheckFailed, DirenvError
from ..core.configuration import Config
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
from ..core.paths import (
    file_exists,
    file_hash,
    find_env_up,
    is_executable,
    look_path,
    path_hash,
)
from ..core.logging import log_debug, log_error, log_status
import sys


def cmd_export(env: dict[str, str], args: list[str], config: Config) -> None:
    log_debug("export: start")
    if env_is_true(env, DIRENV_DISABLE):
        log_debug("direnv is disabled by environment variable")
        return

    target = args[1] if len(args) > 1 else ""
    shell = detect_shell(target)
    if shell is None:
        raise DirenvError(f"unknown target shell '{target}'")

    loaded_rc = config.loaded_rc()
    to_load = find_env_up(config.work_dir, config.load_dotenv)

    if loaded_rc is None and not to_load and not env.get(DIRENV_DIFF):
        return

    if not to_load:
        log_debug("no RC found, unloading")
    elif loaded_rc is None:
        log_debug("no RC (implies no DIRENV_DIFF), loading")
    elif loaded_rc.path != to_load:
        log_debug("new RC, loading")
    else:
        try:
            loaded_rc.times.check()
        except CheckFailed:
            log_debug("file changed, reloading")
        else:
            if env.get(DIRENV_REQUIRED):
                log_debug("required files pending, reloading")
            else:
                log_debug("no update needed")
                return

    previous_env = config.revert(env)
    err: Exception | None = None
    new_env: dict[str, str] | None

    if not to_load:
        if diff_status(build_env_diff(env, previous_env)):
            log_status(config, "unloading")
        new_env = dict(previous_env)
        clean_context(new_env)
    else:
        try:
            new_env, err = config.env_from_rc(to_load, previous_env)
        except DirenvError as exc:
            log_debug(f"err: {exc}")
            raise
        if err is not None:
            log_debug(f"err: {err}")
        if new_env is None:
            if err is not None:
                raise err
            return

    out = diff_status(build_env_diff(previous_env, new_env))
    if out and not config.hide_env_diff:
        log_status(config, "export " + out)

    sys.stdout.write(build_env_diff(env, new_env).to_shell(shell))
    sys.stdout.flush()

    if err is not None:
        raise err


def diff_status(diff: EnvDiff) -> str:
    if not diff.any():
        return ""
    out = []
    for key in diff.prev:
        if key not in diff.next and not key.startswith("DIRENV_"):
            out.append("-" + key)
    for key in diff.next:
        if key.startswith("DIRENV_"):
            continue
        if key in diff.prev:
            out.append("~" + key)
        else:
            out.append("+" + key)
    out.sort()
    return " ".join(out)
