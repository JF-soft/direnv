"""systemd EnvironmentFile adapter."""

from ..core.errors import DirenvError
from .base import Shell


class SystemdShell(Shell):
    """systemd EnvironmentFile support (upstream shell_systemd.go).

    Not a shell: the output is a systemd ``EnvironmentFile`` and there is no
    hook. Removals are skipped because the format cannot unset variables.
    Values keep upstream's sanitizer: if the value contains a newline, a
    backslash or a quote it is re-quoted, stripping any quoting already
    present in the value itself.
    """

    name = "systemd"

    def hook(self) -> str:
        raise DirenvError("this feature is not supported")

    @staticmethod
    def _cut_encapsulated(value: str, quote: str) -> tuple[str, bool]:
        if value.startswith(quote):
            inner = value[len(quote):]
            if inner.endswith(quote):
                return inner[:-len(quote)], True
        return value, False

    @classmethod
    def _sanitize(cls, value: str) -> str:
        if not any(char in value for char in "\n\\\"'"):
            return value
        inner, encapsulated = cls._cut_encapsulated(value, "'")
        if encapsulated:
            return "'" + inner.replace("'", "\\'") + "'"
        inner, _ = cls._cut_encapsulated(value, '"')
        return '"' + inner.replace('"', '\\"') + '"'

    def _export(self, key: str, value: str) -> str:
        return f"{key}={self._sanitize(value)}\n"

    def export(self, export: dict[str, str | None]) -> str:
        return "".join(
            self._export(key, value)
            for key, value in export.items()
            if value is not None
        )

    def dump(self, env: dict[str, str]) -> str:
        return "".join(self._export(key, value) for key, value in env.items())


