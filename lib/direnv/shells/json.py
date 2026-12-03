"""JSON export adapter."""

from .base import Shell


class JsonShell(Shell):
    name = "json"

    def export(self, export: dict[str, str | None]) -> str:
        import json

        return json.dumps(export, indent=2, sort_keys=True)

    def dump(self, env: dict[str, str]) -> str:
        import json

        return json.dumps(env, indent=2, sort_keys=True)


