"""File-based evaluation channel shared by both runtimes.

The evaluating shell appends Watch paths and writes its exported variables to
files provided by the core. The core reads both files in-process, so a first
load does not start a Python process for watch registration or for the dump.
Only the dump encoding differs between runtimes; everything else is shared.
"""

from __future__ import annotations

import os
from enum import Enum
from typing import TYPE_CHECKING

from ..core.constants import DIRENV_DUMP_FILE, DIRENV_WATCH_FILE, DIRENV_WATCHES
from .dump import preserve_non_shell_keys, read_export_dump, read_nul_dump

if TYPE_CHECKING:
    from ..core.authorization import RC
    from ..core.configuration import Config

DIRECTORY_PREFIX = "D:"


class DumpFormat(Enum):
    """The encoding a runtime writes to the dump file."""

    NUL = "nul"
    EXPORT = "export"


_PARSERS = {
    DumpFormat.NUL: read_nul_dump,
    DumpFormat.EXPORT: read_export_dump,
}


class EvaluationChannel:
    """Own the channel files and translate their content into core state."""

    def __init__(self, config: Config, dump_format: DumpFormat) -> None:
        self._config = config
        self._dump_format = dump_format
        prefix = f"direnv-{config.runtime_name}-{os.getpid()}"
        self.watch_path = os.path.join(config.cache_dir, prefix + "-watch")
        self.dump_path = os.path.join(config.cache_dir, prefix + "-dump")

    def prepare_env(self, env: dict[str, str]) -> dict[str, str]:
        """Create empty channel files and expose their paths to the shell."""
        os.makedirs(self._config.cache_dir, exist_ok=True)
        for path in (self.watch_path, self.dump_path):
            with open(path, "w", encoding="utf-8"):
                pass
        prepared = dict(env)
        prepared[DIRENV_WATCH_FILE] = self.watch_path
        prepared[DIRENV_DUMP_FILE] = self.dump_path
        return prepared

    def read(self, rc: RC, initial_env: dict[str, str]):
        """Apply the collected watches and parse the dump.

        Returns the parsed environment with one final Watch list, or ``None``
        and the parse error when the dump is unreadable.
        """
        with open(self.watch_path, "rb") as pending:
            data = pending.read()
        for entry in data.split(b"\0"):
            if not entry:
                continue
            text = entry.decode("utf-8", "surrogateescape")
            if text.startswith(DIRECTORY_PREFIX):
                rc.times.update_dir(text[len(DIRECTORY_PREFIX) :])
            else:
                rc.times.update(text)

        try:
            parsed = _PARSERS[self._dump_format](self.dump_path)
        except (OSError, ValueError) as exc:
            return None, exc
        parsed = preserve_non_shell_keys(parsed, initial_env)
        parsed[DIRENV_WATCHES] = rc.times.marshal()
        return parsed, None

    def cleanup(self) -> None:
        for path in (self.watch_path, self.dump_path):
            try:
                os.unlink(path)
            except OSError:
                pass
