"""gzenv export adapter."""

from ..core.environment import gzenv_marshal
from .base import Shell


class GzEnvShell(Shell):
    name = "gzenv"

    def export(self, export: dict[str, str | None]) -> str:
        return gzenv_marshal(export)

    def dump(self, env: dict[str, str]) -> str:
        return gzenv_marshal(env)


