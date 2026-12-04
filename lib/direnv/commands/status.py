from __future__ import annotations

from ..core.authorization import (
    ALLOW_STATUS_NUMBER,
    DENIED,
    NOT_ALLOWED_MESSAGE,
)
from ..core.configuration import Config
from ..core.errors import DirenvError
from ..core.logging import log_error, log_status
import os


def cmd_status(env: dict[str, str], args: list[str], config: Config) -> None:
    import json

    if len(args) > 1 and args[1] in ("-json", "--json"):
        loaded = config.loaded_rc()
        found = config.find_rc()
        output = {
            "config": {"SelfPath": config.self_path, "ConfigDir": config.conf_dir},
            "runtime": {
                "selection": config.runtime_name,
                "identifier": config.runtime.identifier,
                "library_version": config.runtime.library_version,
            },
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
    print("runtime selection", config.runtime_name)
    print("runtime", config.runtime_identity)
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
