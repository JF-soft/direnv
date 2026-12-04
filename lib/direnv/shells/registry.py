"""Lazy shell registry and target detection.

Importing an adapter happens on first use, so commands that do not need a
shell adapter (for example ``direnv version``) do not pay for all of them.
"""

from __future__ import annotations

import os
from importlib import import_module

_SHELLS: dict[str, tuple[str, str]] = {
    "bash": ("bash", "BashShell"),
    "elvish": ("elvish", "ElvishShell"),
    "fish": ("fish", "FishShell"),
    "gha": ("gha", "GhaShell"),
    "gzenv": ("gzenv", "GzEnvShell"),
    "json": ("json", "JsonShell"),
    "murex": ("murex", "MurexShell"),
    "posix": ("posix", "PosixShell"),
    "pwsh": ("pwsh", "PwshShell"),
    "systemd": ("systemd", "SystemdShell"),
    "tcsh": ("tcsh", "TcshShell"),
    "vim": ("vim", "VimShell"),
    "xonsh": ("xonsh", "XonshShell"),
    "zsh": ("bash", "ZshShell"),
}

# Hidden from the public shell list: xonsh is hook-only and posix is an
# internal serialization target without a hook.
_HIDDEN = frozenset({"xonsh", "posix"})
_CACHE: dict[str, object] = {}


def get_shell(name: str):
    """Return the singleton adapter for ``name``, importing it when needed."""
    shell = _CACHE.get(name)
    if shell is None:
        module_name, class_name = _SHELLS[name]
        package = __name__.rsplit(".", 1)[0]
        module = import_module(f".{module_name}", package)
        shell = getattr(module, class_name)()
        _CACHE[name] = shell
    return shell


def detect_shell(target: str):
    target = os.path.basename(target)
    if target.startswith("-"):
        target = target[1:]
    if target in _SHELLS:
        return get_shell(target)
    return None


def supported_shell_list() -> str:
    return "[" + ", ".join(sorted(name for name in _SHELLS if name not in _HIDDEN)) + "]"
