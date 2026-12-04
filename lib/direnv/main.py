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
import sys
from importlib import import_module

VERSION = "2.38.2"

# Add the parent of the package so `direnv.core`, `direnv.runtime` and
# `direnv.shells` resolve both from a checkout and from an installed tree.
_here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _here not in sys.path:
    sys.path.insert(0, _here)

from direnv.core.constants import CLEAR_COLOR, ERROR_COLOR
from direnv.core.errors import CheckFailed, DirenvError
from direnv.core.logging import setup_logging
from direnv.shells.registry import get_shell, supported_shell_list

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

# Names that used to live in the single module, still exposed for callers and
# tests. Each entry is (module, attribute), resolved on first access only.
_LAZY_EXPORTS = {
    "DIRENV_DIFF": ("direnv.core.constants", "DIRENV_DIFF"),
    "DIRENV_DIR": ("direnv.core.constants", "DIRENV_DIR"),
    "DIRENV_FILE": ("direnv.core.constants", "DIRENV_FILE"),
    "DIRENV_WATCHES": ("direnv.core.constants", "DIRENV_WATCHES"),
    "DIRENV_DUMP_FILE_PATH": ("direnv.core.constants", "DIRENV_DUMP_FILE_PATH"),
    "DirenvError": ("direnv.core.errors", "DirenvError"),
    "CheckFailed": ("direnv.core.errors", "CheckFailed"),
    "build_env_diff": ("direnv.core.environment", "build_env_diff"),
    "clean_context": ("direnv.core.environment", "clean_context"),
    "gzenv_marshal": ("direnv.core.environment", "gzenv_marshal"),
    "gzenv_unmarshal": ("direnv.core.environment", "gzenv_unmarshal"),
    "load_env_diff": ("direnv.core.environment", "load_env_diff"),
    "EnvDiff": ("direnv.core.environment", "EnvDiff"),
    "FileTime": ("direnv.core.watches", "FileTime"),
    "FileTimes": ("direnv.core.watches", "FileTimes"),
    "file_hash": ("direnv.core.paths", "file_hash"),
    "path_hash": ("direnv.core.paths", "path_hash"),
    "parse_duration": ("direnv.core.paths", "parse_duration"),
    "bash_escape": ("direnv.runtime.bash", "bash_escape"),
    "stdlib_text": ("direnv.runtime.bash", "stdlib_text"),
    "Config": ("direnv.core.configuration", "Config"),
}


def __getattr__(name: str):
    target = _LAZY_SHELLS.get(name)
    if target is not None:
        return get_shell(target)
    export = _LAZY_EXPORTS.get(name)
    if export is not None:
        return getattr(import_module(export[0]), export[1])
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_version(env: dict[str, str], args: list[str]) -> None:
    if len(args) > 1:
        at_least = args[1] if args[1].startswith("v") else "v" + args[1]
        if not semver_valid(at_least):
            raise DirenvError(f"{at_least} is not a valid semver version")
        current = VERSION if VERSION.startswith("v") else "v" + VERSION
        if semver_compare(current, at_least) < 0:
            raise DirenvError(
                f"current version {current} is older than the desired version {at_least}"
            )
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


EDITORS = [
    ["editor"],
    ["subl", "-w"],
    ["mate", "-w"],
    ["open", "-t", "-W"],
    ["nano"],
    ["vim"],
    ["emacs"],
]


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
    Command(
        "allow",
        "Grants direnv permission to load the given .envrc or .env file.",
        "allow",
        ["[PATH_TO_RC]"],
        ["permit", "grant"],
    ),
    Command(
        "apply_dump",
        "Accepts a filename containing `direnv dump` output and generates a series of bash export statements to apply the given env",
        "apply_dump",
        ["FILE"],
        [],
        True,
    ),
    Command(
        "show_dump",
        "Show the data inside of a dump for debugging purposes",
        "show_dump",
        ["DUMP"],
        [],
        True,
    ),
    Command(
        "check-required",
        "Checks if required files have been allowed",
        "check_required",
        ["SHELL", "ENVRC_PATH", "PATH..."],
        [],
        True,
    ),
    Command(
        "block",
        "Revokes the authorization of a given .envrc or .env file.",
        "deny",
        ["[PATH_TO_RC]"],
        ["deny", "disallow", "revoke"],
    ),
    Command(
        "dotenv",
        "Transforms a .env file to evaluatable `export KEY=PAIR` statements",
        "dotenv",
        ["[SHELL]", "[PATH_TO_DOTENV]"],
        [],
        True,
    ),
    Command(
        "dump",
        "Used to export the inner bash state at the end of execution",
        "dump",
        ["[SHELL]", "[FILE]"],
        [],
        True,
    ),
    Command(
        "edit",
        "Opens PATH_TO_RC or the current .envrc or .env into an $EDITOR and allow\n  the file to be loaded afterwards.",
        "edit",
        ["[PATH_TO_RC]"],
        [],
    ),
    Command(
        "exec",
        "Executes a command after loading the first .envrc or .env found in DIR",
        "exec",
        ["DIR", "COMMAND", "[...ARGS]"],
        [],
    ),
    Command(
        "export",
        "Loads an .envrc or .env and prints the diff in terms of exports.\n  Supported SHELL values are: "
        + supported_shell_list(),
        "export",
        ["SHELL"],
        [],
    ),
    Command(
        "fetchurl",
        "Fetches a given URL into direnv's CAS",
        "fetchurl",
        ["<url>", "[<integrity-hash>]"],
        [],
    ),
    Command("help", "Shows this help", "help", ["[SHOW_PRIVATE]"], ["--help"]),
    Command("hook", "Used to setup the shell hook", "hook", ["SHELL"], []),
    Command("prune", "Removes old allowed and required files", "prune", [], []),
    Command("reload", "Triggers an env reload", "reload", [], []),
    Command("status", "Prints some debug status information", "status", ["[--json]"], []),
    Command(
        "stdlib", "Displays the stdlib available in the .envrc execution context", "stdlib", [], []
    ),
    Command(
        "version",
        "prints the version or checks that direnv is no older than VERSION_AT_LEAST.",
        "version",
        ["[VERSION_AT_LEAST]"],
        ["--version"],
    ),
    Command(
        "watch",
        "Adds a path to the list that direnv watches for changes",
        "watch",
        ["SHELL", "PATH..."],
        [],
        True,
    ),
    Command(
        "watch-dir",
        "Recursively adds a directory to the list that direnv watches for changes",
        "watch_dir",
        ["SHELL", "DIR"],
        [],
        True,
    ),
    Command(
        "watch-list",
        "Pipe pairs of `mtime path` to stdin to build a list of files to watch.",
        "watch_list",
        ["[SHELL]"],
        [],
        True,
    ),
    Command("watch-print", "prints the watched paths", "watch_print", ["[--null]"], [], True),
    Command(
        "current",
        "Reports whether direnv's view of a file is current (or stale)",
        "current",
        ["PATH"],
        [],
        True,
    ),
    Command("log", "Logs a given message", "log", ["[--status | --error]", "<message>"], []),
]

COMMANDS_BY_NAME: dict[str, Command] = {}
for _command in COMMANDS:
    COMMANDS_BY_NAME[_command.name] = _command
    for _alias in _command.aliases:
        COMMANDS_BY_NAME[_alias] = _command


_ACTION_MODULES: dict[str, tuple[str, str]] = {
    "allow": ("direnv.commands.allow", "cmd_allow"),
    "deny": ("direnv.commands.allow", "cmd_deny"),
    "check_required": ("direnv.commands.allow", "cmd_check_required"),
    "watch": ("direnv.commands.watch", "cmd_watch"),
    "watch_dir": ("direnv.commands.watch", "cmd_watch_dir"),
    "watch_list": ("direnv.commands.watch", "cmd_watch_list"),
    "watch_print": ("direnv.commands.watch", "cmd_watch_print"),
    "current": ("direnv.commands.state", "cmd_current"),
    "dump": ("direnv.commands.state", "cmd_dump"),
    "apply_dump": ("direnv.commands.state", "cmd_apply_dump"),
    "show_dump": ("direnv.commands.state", "cmd_show_dump"),
    "dotenv": ("direnv.commands.dotenv", "cmd_dotenv"),
    "exec": ("direnv.commands.exec", "cmd_exec"),
    "hook": ("direnv.commands.hook", "cmd_hook"),
    "stdlib": ("direnv.commands.hook", "cmd_stdlib"),
    "status": ("direnv.commands.status", "cmd_status"),
    "reload": ("direnv.commands.status", "cmd_reload"),
    "log": ("direnv.commands.status", "cmd_log"),
    "fetchurl": ("direnv.commands.fetchurl", "cmd_fetchurl"),
    "prune": ("direnv.commands.prune", "cmd_prune"),
    "edit": ("direnv.commands.edit", "cmd_edit"),
    "export": ("direnv.commands.export", "cmd_export"),
}

_CONFIG_ACTIONS = frozenset(
    {
        "allow",
        "deny",
        "check_required",
        "export",
        "exec",
        "hook",
        "stdlib",
        "status",
        "reload",
        "log",
        "fetchurl",
        "prune",
        "edit",
    }
)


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
    if action == "help":
        cmd_help(env, args)
        return
    if action == "version":
        cmd_version(env, args)
        return

    module_name, func_name = _ACTION_MODULES[action]
    config = None
    if action in _CONFIG_ACTIONS:
        from direnv.core.configuration import Config

        config = Config(env)
    func = getattr(import_module(module_name), func_name)
    if config is None:
        func(env, args)
    else:
        func(env, args, config)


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
