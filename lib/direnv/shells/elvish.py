"""Elvish adapter."""

from .base import Shell


class ElvishShell(Shell):
    name = "elvish"

    def hook(self) -> str:
        return """## hook for direnv
set @edit:before-readline = $@edit:before-readline {
\ttry {
\t\tvar m = [("{{.SelfPath}}" export elvish | from-json)]
\t\tif (> (count $m) 0) {
\t\t\tset m = (all $m)
\t\t\tkeys $m | each { |k|
\t\t\t\tif $m[$k] {
\t\t\t\t\tset-env $k $m[$k]
\t\t\t\t} else {
\t\t\t\t\tunset-env $k
\t\t\t\t}
\t\t\t}
\t\t}
\t} catch e {
\t\techo $e
\t}
}
"""

    def export(self, export: dict[str, str | None]) -> str:
        import json

        return json.dumps(export, separators=(",", ":")) + "\n"

    def dump(self, env: dict[str, str]) -> str:
        import json

        return json.dumps(env, separators=(",", ":")) + "\n"


