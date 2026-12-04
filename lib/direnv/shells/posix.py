"""POSIX-safe export statements for internal shell snippets.

This adapter serializes variables for POSIX sh scripts evaluated by the
POSIX runtime. It has no hook and is hidden from the public shell list: it is
an output format used by commands such as dotenv and watch, not an
interactive shell integration.
"""

from __future__ import annotations

import shlex

from .base import Shell


class PosixShell(Shell):
    name = "posix"

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            name = shlex.quote(key)
            if value is None:
                out.append(f"unset {name} ;\n")
            else:
                out.append(f"export {name}={shlex.quote(value)};\n")
        return "".join(out)
