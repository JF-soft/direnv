#!/usr/bin/python3
# -*- coding: utf-8 -*-
#
# direnv — compatible clone written in Python.
#
# This program implements the same protocol as direnv: it does not modify the
# environment of the shell that invokes it, but prints the changes so that the
# shell hook can evaluate them.
#
# MIT license. The stdlib.sh file is reused from upstream/direnv without
# modifications and keeps its copyright notice.
#
# The absolute shebang selects the msys Python under MSYS2, not the native
# MinGW one that /usr/bin/env python3 can find from a UCRT64/MINGW shell (see
# bin/direnv).
#
# Only the Python standard library is used.

from __future__ import annotations

import os
import stat
import sys
import time

VERSION = "2.38.2"

# The internal package lives next to this file. Adding the directory keeps
# imports working when the module is loaded directly (tests) as well as
# through bin/direnv or `python3 lib/direnv_mod.py`.
_here = os.path.dirname(os.path.abspath(__file__))
if _here not in sys.path:
    sys.path.insert(0, _here)

from direnv.core.authorization import (
    ALLOWED,
    ALLOW_STATUS_NUMBER,
    DENIED,
    NOT_ALLOWED,
    NOT_ALLOWED_MESSAGE,
    RC,
    find_rc,
)
from direnv.core.configuration import Config
from direnv.core.constants import (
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
from direnv.core.environment import (
    IGNORED_KEYS,
    EnvDiff,
    build_env_diff,
    clean_context,
    env_is_true,
    gzenv_marshal,
    gzenv_unmarshal,
    ignored_env,
    load_env_diff,
    to_go_env,
)
from direnv.core.errors import CheckFailed, DirenvError
from direnv.core.logging import (
    log_debug,
    log_error,
    log_msg,
    log_status,
    setup_logging,
)
from direnv.core.paths import (
    each_dir,
    file_exists,
    file_hash,
    find_env_up,
    find_up,
    is_executable,
    look_path,
    parse_duration,
    path_hash,
    touch,
    xdg_cache_dir,
    xdg_config_dir,
    xdg_data_dir,
)
from direnv.core.watches import FileTime, FileTimes, get_latest_stat
from direnv.runtime.bash import bash_escape, stdlib_file, stdlib_text
from direnv.shells.registry import detect_shell, get_shell, supported_shell_list

# Compatibility names for callers that access an adapter through the module.
# Resolved on first attribute access so startup does not import every shell.
_LAZY_SHELLS = {
    "BASH": "bash",
    "ZSH": "zsh",
    "JSON_SHELL": "json",
    "GZENV": "gzenv",
    "ELVISH": "elvish",
    "FISH": "fish",
    "TCSH": "tcsh",
    "PWSH": "pwsh",
    "GHA": "gha",
    "VIM": "vim",
    "MUREX": "murex",
    "SYSTEMD": "systemd",
    "XONSH": "xonsh",
}


def __getattr__(name: str):
    target = _LAZY_SHELLS.get(name)
    if target is not None:
        return get_shell(target)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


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


def _rc_arg_path(args: list[str]) -> str:
    if len(args) > 1:
        rc_path = os.path.abspath(args[1])
        if not os.path.exists(rc_path):
            raise DirenvError(f"{args[1]} does not exist")
        rc_path = os.path.realpath(rc_path)
        return rc_path
    return os.getcwd()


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
            print(f"creating a symlink back from {config.allow_dir()} to {old_allow_dir} for back-compat.")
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


def cmd_status(env: dict[str, str], args: list[str], config: Config) -> None:
    import json

    if len(args) > 1 and args[1] in ("-json", "--json"):
        loaded = config.loaded_rc()
        found = config.find_rc()
        output = {
            "config": {"SelfPath": config.self_path, "ConfigDir": config.conf_dir},
            "state": {
                "loadedRC": None
                if loaded is None
                else {"path": loaded.path, "allowed": ALLOW_STATUS_NUMBER[loaded.allowed()]},
                "foundRC": None
                if found is None
                else {"path": found.path, "allowed": ALLOW_STATUS_NUMBER[found.allowed()]},
            },
        }
        print(json.dumps(output, indent=2, sort_keys=True))
        return

    print("direnv exec path", config.self_path)
    print("DIRENV_CONFIG", config.conf_dir)
    print("bash_path", config.bash_path)
    print("disable_stdin", config.disable_stdin)
    print("warn_timeout", config.warn_timeout)
    print("whitelist.prefix", config.whitelist_prefix)
    print("whitelist.exact", config.whitelist_exact)

    loaded = config.loaded_rc()
    found = config.find_rc()
    if loaded is not None:
        format_rc("Loaded", loaded)
    else:
        print("No .envrc or .env loaded")
    if found is not None:
        format_rc("Found", found)
    else:
        print("No .envrc or .env found")


def format_rc(desc: str, rc: RC) -> None:
    work_dir = os.path.dirname(rc.path)
    print(desc, "RC path", rc.path)
    for item in rc.times.list:
        print(desc, "watch:", item.formatted(work_dir))
    print(desc, "RC allowed", ALLOW_STATUS_NUMBER[rc.allowed()])
    print(desc, "RC allowPath", rc.allow_path)


def cmd_reload(env: dict[str, str], args: list[str], config: Config) -> None:
    found = config.find_rc()
    if found is None:
        raise DirenvError(".envrc not found")
    if found.allowed() == DENIED:
        raise DirenvError(NOT_ALLOWED_MESSAGE % found.path)
    found.touch()


def cmd_log(env: dict[str, str], args: list[str], config: Config) -> None:
    if len(args) != 3:
        raise DirenvError("invalid arguments")
    log_type, message = args[1], args[2]
    if log_type in ("--status", "-status"):
        log_status(config, message)
    elif log_type in ("--error", "-error"):
        log_error(config, message)
    else:
        raise DirenvError(f"invalid log-type '{log_type}'")


def cmd_version(env: dict[str, str], args: list[str]) -> None:
    if len(args) > 1:
        at_least = args[1] if args[1].startswith("v") else "v" + args[1]
        if not semver_valid(at_least):
            raise DirenvError(f"{at_least} is not a valid semver version")
        current = VERSION if VERSION.startswith("v") else "v" + VERSION
        if semver_compare(current, at_least) < 0:
            raise DirenvError(f"current version {current} is older than the desired version {at_least}")
    else:
        print(VERSION)


def semver_valid(version: str) -> bool:
    import re

    return re.match(r"^v\d+\.\d+\.\d+([-+].*)?$", version) is not None


def semver_compare(a: str, b: str) -> int:
    import re

    def parts(version: str):
        version = version[1:] if version.startswith("v") else version
        core = re.split(r"[-+]", version, 1)[0]
        return tuple(int(part) for part in core.split(".")[:3])

    pa, pb = parts(a), parts(b)
    return (pa > pb) - (pa < pb)


def cmd_fetchurl(env: dict[str, str], args: list[str], config: Config) -> None:
    if len(args) < 2:
        raise DirenvError("missing URL argument")

    url = args[1]
    integrity = ""
    if len(args) > 2:
        integrity = args[2].replace("_", "/")
        parse_sri(integrity)  # validate

    cas_dir = os.path.join(config.cache_dir, "cas")

    if integrity:
        algo, digest = parse_sri(integrity)
        cached = os.path.join(cas_dir, digest.hex())
        if file_exists(cached):
            print(cached)
            return

    # Deferred imports: these modules are expensive to import and only
    # fetchurl needs them. Startup time matters on every export (see the
    # process-fork performance note).
    import base64
    import hashlib
    import tempfile
    import urllib.request

    os.makedirs(cas_dir, mode=0o755, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix="tmp", dir=cas_dir)
    try:
        hasher = hashlib.sha256()
        with os.fdopen(fd, "wb") as tmp_file:
            try:
                with urllib.request.urlopen(url) as response:
                    if getattr(response, "status", 200) != 200:
                        raise DirenvError(f"expected status code 200 but got {response.status}")
                    while True:
                        chunk = response.read(65536)
                        if not chunk:
                            break
                        tmp_file.write(chunk)
                        hasher.update(chunk)
            except Exception as exc:  # noqa: BLE001
                raise DirenvError(str(exc)) from exc
        os.chmod(tmp_path, 0o500)
        calculated = "sha256-" + base64.b64encode(hasher.digest()).decode("ascii")
        if integrity and calculated != integrity:
            raise DirenvError(f"hash mismatch. Expected '{integrity}' but got '{calculated}'")
        cas_file = os.path.join(cas_dir, hasher.hexdigest())
        if not file_exists(cas_file):
            os.replace(tmp_path, cas_file)
            tmp_path = ""
        if not integrity:
            if sys.stdout.isatty():
                print(f"Found hash: {calculated}\n")
                print("Invoke fetchurl again with the hash as an argument to get the disk location:\n")
                print(f'  direnv fetchurl "{url}" "{calculated}"')
                print(f"  #=> {cas_file}")
            else:
                print(calculated)
        else:
            print(cas_file)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


def parse_sri(value: str):
    import base64

    if "-" not in value:
        raise DirenvError(f"sri: not a hash {value}")
    algo, encoded = value.split("-", 1)
    if algo not in ("sha256", "sha384", "sha512"):
        raise DirenvError(f"sri: unsupported algo {algo}")
    try:
        digest = base64.b64decode(encoded, validate=True)
    except Exception as exc:  # noqa: BLE001
        raise DirenvError(str(exc)) from exc
    return algo, digest


def cmd_prune(env: dict[str, str], args: list[str], config: Config) -> None:
    allowed_dir = config.allow_dir()
    valid_envrcs: dict[str, str] = {}
    try:
        names = os.listdir(allowed_dir)
    except OSError as exc:
        raise DirenvError(str(exc)) from exc

    for name in names:
        filename = os.path.join(allowed_dir, name)
        if os.path.isdir(filename):
            continue
        try:
            with open(filename, "r", encoding="utf-8") as fh:
                envrc = fh.read().strip()
        except OSError:
            continue
        if not envrc:
            continue
        if not file_exists(envrc):
            os.remove(filename)
            continue
        try:
            digest = file_hash(envrc)
        except OSError:
            os.remove(filename)
            continue
        if digest != name:
            os.remove(filename)
        else:
            valid_envrcs[path_hash(envrc)] = envrc

    required_root = config.allowed_required_dir()
    if not os.path.isdir(required_root):
        return
    for entry in os.listdir(required_root):
        subdir = os.path.join(required_root, entry)
        envrc = valid_envrcs.get(entry)
        if envrc is None:
            import shutil

            shutil.rmtree(subdir, ignore_errors=True)
            continue
        envrc_dir = os.path.dirname(envrc)
        try:
            files = os.listdir(subdir)
        except OSError:
            continue
        for digest in files:
            filename = os.path.join(subdir, digest)
            try:
                with open(filename, "r", encoding="utf-8") as fh:
                    rel_path = fh.read().strip()
            except OSError:
                continue
            abs_path = os.path.join(envrc_dir, rel_path)
            try:
                current = file_hash(abs_path)
            except OSError:
                current = ""
            if current != digest:
                os.remove(filename)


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


EDITORS = [["editor"], ["subl", "-w"], ["mate", "-w"], ["open", "-t", "-W"], ["nano"], ["vim"], ["emacs"]]


def detect_editor(pathenv: str) -> str:
    for editor in EDITORS:
        if look_path(editor[0], pathenv):
            return " ".join(editor)
    return ""


def cmd_help(env: dict[str, str], args: list[str]) -> None:
    show_private = len(args) > 1
    print(f"direnv v{VERSION}")
    print("Usage: direnv COMMAND [...ARGS]")
    print("")
    print("Available commands")
    print("------------------")
    for command in COMMANDS:
        opts = (" " + " ".join(command.args)) if command.args else ""
        if command.private:
            if show_private:
                print(f"*{command.name}{opts}:")
                print(f"  {command.desc}")
        else:
            print(f"{command.name}{opts}:")
            aliases = [alias for alias in command.aliases if not alias.startswith("-")]
            if aliases:
                print(f"  aliases: {', '.join(aliases)}")
            print(f"  {command.desc}")
    if show_private:
        print("* = private commands")


# ---------------------------------------------------------------------------
# .env parser (port of pkg/dotenv)
# ---------------------------------------------------------------------------

# The pattern is compiled lazily: `re` is expensive to import and only the
# `.env` parser, semver checks and log filters need it.
_LINE_PATTERN = r"""
    \A
    \s*
    (?:
      |
      \#.*
      |
      (?:export\s+)?
      ([\w\.]+)
      (?:\s*=\s*|:\s+?)
      (
        '(?:\\.|[^'])*'
        |
        "(?:\\.|[^"])*"
        |
        [^\s\#\n]+
      )?
      \s*
      (?:\#.*)?
    )
    \Z
    """

_LINE_RE = None


def line_re():
    global _LINE_RE
    if _LINE_RE is None:
        import re

        _LINE_RE = re.compile(_LINE_PATTERN, re.VERBOSE)
    return _LINE_RE


def dotenv_parse(data: str) -> dict[str, str]:
    import re

    result: dict[str, str] = {}
    pattern = line_re()
    lines = re.split(r"[\r\n]+", data)
    in_multiline = False
    multiline_value = ""
    quote_char = ""

    for line in lines:
        if in_multiline:
            multiline_value += "\n" + line
            if line.rstrip().endswith(quote_char):
                match = pattern.match(multiline_value)
                if match and len(match.groups()) >= 2 and match.group(1) and match.group(2):
                    parse_dotenv_value(match.group(1), match.group(2), result)
                in_multiline = False
            continue

        trimmed = line.lstrip(" \t")
        if not trimmed.startswith("#") and ("=" in line or ":" in line):
            sep_index = min(
                (index for index in (line.find("="), line.find(":")) if index >= 0),
                default=-1,
            )
            if 0 < sep_index < len(line) - 1:
                after_sep = line[sep_index + 1 :]
                trimmed_after = after_sep.lstrip(" \t")
                if trimmed_after and trimmed_after[0] in "\"'":
                    if dotenv_unclosed_quote(trimmed_after):
                        quote_char = trimmed_after[0]
                        in_multiline = True
                        multiline_value = line
                        continue

        match = pattern.match(line)
        if not match:
            raise DirenvError(f"invalid line: {line}")
        if not match.group(1):
            continue
        parse_dotenv_value(match.group(1), match.group(2) or "", result)

    if in_multiline:
        raise DirenvError("unclosed quoted value in .env file")
    return result


def dotenv_unclosed_quote(value: str) -> bool:
    quote = value[0]
    i = 1
    while i < len(value):
        char = value[i]
        if char == "\\":
            if i + 1 < len(value) and value[i + 1] == quote:
                i += 2
                continue
        elif char == quote:
            return False
        i += 1
    return True


def parse_dotenv_value(key: str, value: str, dotenv: dict[str, str]) -> None:
    import re

    if len(value) <= 1:
        dotenv[key] = value
        return

    single_quoted = False
    if value[0] == "'" and value[-1] == "'":
        single_quoted = True
        value = value[1:-1]
    elif value[0] == '"' and value[-1] == '"':
        value = value[1:-1]
        value = value.replace("\\n", "\n").replace("\\r", "\r")
        value = re.sub(r"\\([^$])", r"\1", value)

    if not single_quoted:
        value = dotenv_expand_env(value, dotenv)

    dotenv[key] = value


def dotenv_expand_env(value: str, dotenv: dict[str, str]) -> str:
    def expander(text: str) -> str:
        env_key, default, has_default = split_key_and_default(text, ":-")
        if env_key in dotenv:
            return dotenv[env_key]
        env_value = os.environ.get(env_key, "")
        if not env_value and has_default:
            return default
        return env_value

    out = []
    while True:
        index = value.find("\\$")
        if index < 0:
            break
        out.append(os_expand(value[:index], expander))
        out.append("$")
        value = value[index + 2 :]
    out.append(os_expand(value, expander))
    return "".join(out)


def split_key_and_default(value: str, sep: str):
    before, found, after = value.partition(sep)
    if not found:
        return value, "", False
    return before, after, True


def os_expand(value: str, mapping) -> str:
    out = []
    i = 0
    while i < len(value):
        char = value[i]
        if char != "$":
            out.append(char)
            i += 1
            continue
        if i + 1 >= len(value):
            out.append("$")
            break
        if value[i + 1] == "{":
            end = value.find("}", i + 2)
            if end < 0:
                out.append("$")
                i += 1
                continue
            out.append(mapping(value[i + 2 : end]))
            i = end + 1
            continue
        j = i + 1
        while j < len(value) and (value[j].isalnum() or value[j] == "_"):
            j += 1
        if j == i + 1:
            out.append("$")
            i += 1
        else:
            out.append(mapping(value[i + 1 : j]))
            i = j
    return "".join(out)


# ---------------------------------------------------------------------------
# Command table
# ---------------------------------------------------------------------------


class Command:
    __slots__ = ("name", "desc", "action", "args", "aliases", "private")

    def __init__(
        self,
        name: str,
        desc: str,
        action: str,
        args: list[str],
        aliases: list[str],
        private: bool = False,
    ) -> None:
        self.name = name
        self.desc = desc
        self.action = action
        self.args = args
        self.aliases = aliases
        self.private = private


COMMANDS = [
    Command("allow", "Grants direnv permission to load the given .envrc or .env file.", "allow", ["[PATH_TO_RC]"], ["permit", "grant"]),
    Command("apply_dump", "Accepts a filename containing `direnv dump` output and generates a series of bash export statements to apply the given env", "apply_dump", ["FILE"], [], True),
    Command("show_dump", "Show the data inside of a dump for debugging purposes", "show_dump", ["DUMP"], [], True),
    Command("check-required", "Checks if required files have been allowed", "check_required", ["SHELL", "ENVRC_PATH", "PATH..."], [], True),
    Command("block", "Revokes the authorization of a given .envrc or .env file.", "deny", ["[PATH_TO_RC]"], ["deny", "disallow", "revoke"]),
    Command("dotenv", "Transforms a .env file to evaluatable `export KEY=PAIR` statements", "dotenv", ["[SHELL]", "[PATH_TO_DOTENV]"], [], True),
    Command("dump", "Used to export the inner bash state at the end of execution", "dump", ["[SHELL]", "[FILE]"], [], True),
    Command("edit", "Opens PATH_TO_RC or the current .envrc or .env into an $EDITOR and allow\n  the file to be loaded afterwards.", "edit", ["[PATH_TO_RC]"], []),
    Command("exec", "Executes a command after loading the first .envrc or .env found in DIR", "exec", ["DIR", "COMMAND", "[...ARGS]"], []),
    Command("export", "Loads an .envrc or .env and prints the diff in terms of exports.\n  Supported SHELL values are: " + supported_shell_list(), "export", ["SHELL"], []),
    Command("fetchurl", "Fetches a given URL into direnv's CAS", "fetchurl", ["<url>", "[<integrity-hash>]"], []),
    Command("help", "Shows this help", "help", ["[SHOW_PRIVATE]"], ["--help"]),
    Command("hook", "Used to setup the shell hook", "hook", ["SHELL"], []),
    Command("prune", "Removes old allowed and required files", "prune", [], []),
    Command("reload", "Triggers an env reload", "reload", [], []),
    Command("status", "Prints some debug status information", "status", ["[--json]"], []),
    Command("stdlib", "Displays the stdlib available in the .envrc execution context", "stdlib", [], []),
    Command("version", "prints the version or checks that direnv is no older than VERSION_AT_LEAST.", "version", ["[VERSION_AT_LEAST]"], ["--version"]),
    Command("watch", "Adds a path to the list that direnv watches for changes", "watch", ["SHELL", "PATH..."], [], True),
    Command("watch-dir", "Recursively adds a directory to the list that direnv watches for changes", "watch_dir", ["SHELL", "DIR"], [], True),
    Command("watch-list", "Pipe pairs of `mtime path` to stdin to build a list of files to watch.", "watch_list", ["[SHELL]"], [], True),
    Command("watch-print", "prints the watched paths", "watch_print", ["[--null]"], [], True),
    Command("current", "Reports whether direnv's view of a file is current (or stale)", "current", ["PATH"], [], True),
    Command("log", "Logs a given message", "log", ["[--status | --error]", "<message>"], []),
]

COMMANDS_BY_NAME: dict[str, Command] = {}
for _command in COMMANDS:
    COMMANDS_BY_NAME[_command.name] = _command
    for _alias in _command.aliases:
        COMMANDS_BY_NAME[_alias] = _command


def dispatch(env: dict[str, str], argv: list[str]) -> None:
    if not argv:
        command = COMMANDS_BY_NAME["help"]
        args = ["help"]
    else:
        command = COMMANDS_BY_NAME.get(argv[0])
        if command is None:
            raise DirenvError(f'command "{argv[0]}" not found')
        args = [argv[0]] + argv[1:]

    action = command.action

    # Commands that do not need configuration.
    if action == "help":
        cmd_help(env, args)
        return
    if action == "version":
        cmd_version(env, args)
        return
    if action == "dump":
        cmd_dump(env, args)
        return
    if action == "apply_dump":
        cmd_apply_dump(env, args)
        return
    if action == "show_dump":
        cmd_show_dump(env, args)
        return
    if action == "dotenv":
        cmd_dotenv(env, args)
        return
    if action == "watch":
        cmd_watch(env, args)
        return
    if action == "watch_dir":
        cmd_watch_dir(env, args)
        return
    if action == "watch_list":
        cmd_watch_list(env, args)
        return
    if action == "watch_print":
        cmd_watch_print(env, args)
        return
    if action == "current":
        cmd_current(env, args)
        return

    config = Config(env)

    if action == "allow":
        cmd_allow(env, args, config)
    elif action == "deny":
        cmd_deny(env, args, config)
    elif action == "check_required":
        cmd_check_required(env, args, config)
    elif action == "export":
        cmd_export(env, args, config)
    elif action == "exec":
        cmd_exec(env, args, config)
    elif action == "hook":
        cmd_hook(env, args, config)
    elif action == "stdlib":
        cmd_stdlib(env, args, config)
    elif action == "status":
        cmd_status(env, args, config)
    elif action == "reload":
        cmd_reload(env, args, config)
    elif action == "log":
        cmd_log(env, args, config)
    elif action == "fetchurl":
        cmd_fetchurl(env, args, config)
    elif action == "prune":
        cmd_prune(env, args, config)
    elif action == "edit":
        cmd_edit(env, args, config)
    else:  # pragma: no cover - safety net
        raise DirenvError(f"command \"{args[0]}\" not found")


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    env = dict(os.environ)
    # direnv removes PWD from the process: it may contain symbolic links.
    os.environ.pop("PWD", None)
    setup_logging(env)
    try:
        dispatch(env, argv)
        return 0
    except DirenvError as exc:
        sys.stderr.write(f"{ERROR_COLOR}direnv: error {exc}{CLEAR_COLOR}\n")
        return 1
    except CheckFailed as exc:
        sys.stderr.write(f"{ERROR_COLOR}direnv: error {exc}{CLEAR_COLOR}\n")
        return 1
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
