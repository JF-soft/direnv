from __future__ import annotations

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
from ..core.errors import CheckFailed, DirenvError
from ..runtime.bash import bash_escape, stdlib_file, stdlib_text
from ..shells.registry import detect_shell, get_shell, supported_shell_list
from ..core.paths import (
    file_exists,
    file_hash,
    find_env_up,
    is_executable,
    look_path,
    path_hash,
)
from ..core.authorization import (
    ALLOWED,
    ALLOW_STATUS_NUMBER,
    DENIED,
    NOT_ALLOWED,
    NOT_ALLOWED_MESSAGE,
    find_rc,
)
import os
import sys


def cmd_allow(env: dict[str, str], args: list[str], config: Config) -> None:
    rc_path = _rc_arg_path(args)

    if not os.path.exists(config.allow_dir()):
        old_allow_dir = os.path.join(config.conf_dir, "allow")
        if os.path.exists(old_allow_dir):
            print(
                "\nMigrating the allow data to the new location\n\n"
                "The allowed .envrc or .env permissions used to be stored in the XDG_CONFIG_HOME. It's\n"
                "better to keep that folder for user-editable configuration so the data is\n"
                "being moved to XDG_DATA_HOME.\n"
            )
            print(f"moving {old_allow_dir} to {config.allow_dir()}")
            os.makedirs(os.path.dirname(config.allow_dir()), mode=0o755, exist_ok=True)
            os.rename(old_allow_dir, config.allow_dir())
            print(
                f"creating a symlink back from {config.allow_dir()} to {old_allow_dir} for back-compat."
            )
            os.symlink(config.allow_dir(), old_allow_dir)
            print("")
            print("All done, have a nice day!")

    rc = find_rc(rc_path, config)
    if rc is None:
        if config.load_dotenv:
            raise DirenvError(".envrc or .env file not found")
        raise DirenvError(".envrc file not found")

    rc.allow()

    required = env.get(DIRENV_REQUIRED, "")
    if required:
        allow_required_files(rc.path, required, config)


def allow_required_files(rc_path: str, required_paths: str, config: Config) -> None:
    rc_dir = os.path.dirname(rc_path)
    envrc_hash = path_hash(rc_path)
    allowed_dir = os.path.join(config.allowed_required_dir(), envrc_hash)
    os.makedirs(allowed_dir, mode=0o755, exist_ok=True)

    for rel_path in required_paths.split(":"):
        if not rel_path:
            continue
        abs_path = os.path.join(rc_dir, rel_path)
        try:
            digest = file_hash(abs_path)
        except FileNotFoundError as exc:
            raise DirenvError(f"required file does not exist: {rel_path}") from exc
        except OSError as exc:
            raise DirenvError(f"failed to hash required file {rel_path}: {exc}") from exc
        with open(os.path.join(allowed_dir, digest), "w", encoding="utf-8") as fh:
            fh.write(rel_path + "\n")
        print(f"direnv: allowing {rel_path}")


def cmd_deny(env: dict[str, str], args: list[str], config: Config) -> None:
    rc_path = _rc_arg_path(args)
    rc = find_rc(rc_path, config)
    if rc is None:
        if config.load_dotenv:
            raise DirenvError(".envrc or .env file not found")
        raise DirenvError(".envrc file not found")

    allowed_dir = os.path.join(config.allowed_required_dir(), path_hash(rc.path))
    if os.path.exists(allowed_dir):
        import shutil

        shutil.rmtree(allowed_dir)
    rc.deny()


def cmd_check_required(env: dict[str, str], args: list[str], config: Config) -> None:
    if len(args) < 2:
        raise DirenvError("a shell name is required")
    if len(args) < 3:
        raise DirenvError("an envrc path is required")
    if len(args) < 4:
        raise DirenvError("at least one file path is required")

    shell = detect_shell(args[1])
    if shell is None:
        raise DirenvError(f"unknown target shell '{args[1]}'")

    envrc_path = os.path.abspath(args[2])
    envrc_dir = os.path.dirname(envrc_path)
    allowed_dir = os.path.join(config.allowed_required_dir(), path_hash(envrc_path))

    missing: list[str] = []
    for rel_path in args[3:]:
        if os.path.isabs(rel_path):
            message = "require_allowed: path must be relative: " + rel_path
            print(f"log_error {bash_escape(message)};")
            print("exit 1;")
            return
        if ".." in rel_path:
            message = "require_allowed: path must not contain '..': " + rel_path
            print(f"log_error {bash_escape(message)};")
            print("exit 1;")
            return

        abs_path = os.path.join(envrc_dir, rel_path)
        try:
            digest = file_hash(abs_path)
        except OSError:
            missing.append(rel_path)
            continue
        if not os.path.exists(os.path.join(allowed_dir, digest)):
            missing.append(rel_path)

    if missing:
        sys.stdout.write(shell.export({DIRENV_REQUIRED: ":".join(missing)}))
        if len(missing) == 1:
            file_list = missing[0] + " requires"
        else:
            file_list = " and ".join(missing) + " require"
        message = file_list + " approval. Run 'direnv allow' to approve."
        print(f"log_error {bash_escape(message)};")
        print("exit 0;")


def _rc_arg_path(args: list[str]) -> str:
    if len(args) > 1:
        rc_path = os.path.abspath(args[1])
        if not os.path.exists(rc_path):
            raise DirenvError(f"{args[1]} does not exist")
        rc_path = os.path.realpath(rc_path)
        return rc_path
    return os.getcwd()
