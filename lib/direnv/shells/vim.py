"""Vim plugin adapter."""

from ..core.errors import DirenvError
from .base import Shell


class VimShell(Shell):
    """Vim support for the direnv.vim plugin (upstream shell_vim.go).

    The output is Vim script: ``call setenv(...)`` per variable and ``v:null``
    for removals. There is no hook; use the plugin instead.

    Port of the vim escaping fix (direnv/direnv#1673, clone #23; report #1676
    was closed as a duplicate): Vim script single-quoted strings do not
    interpret escapes, so values are emitted as double-quoted strings with
    backslashes doubled, double quotes escaped with a backslash, and
    newlines as the escaped-n sequence that setenv exports as a real LF.
    """

    name = "vim"

    def hook(self) -> str:
        raise DirenvError("this feature is not supported. Install the direnv.vim plugin instead")

    @staticmethod
    def _escape(value: str) -> str:
        value = (
            value.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\n", "\\n")
        )
        return '"' + value + '"'

    def _export(self, key: str, value: str) -> str:
        return f"call setenv({self._escape(key)},{self._escape(value)})\n"

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if value is None:
                out.append(f"call setenv({self._escape(key)},v:null)\n")
            else:
                out.append(self._export(key, value))
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        return "".join(self._export(key, value) for key, value in env.items())
