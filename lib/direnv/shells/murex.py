"""Murex adapter."""

from .base import Shell


class MurexShell(Shell):
    """Murex shell support (upstream shell_murex.go).

    Both `export` and `dump` emit a single JSON document; the hook (installed
    with `direnv hook murex`) parses it with `formap` and applies it with
    `export`. The output matches Go's encoding/json, which upstream uses:
    compact, sorted keys, literal UTF-8, HTML-escaped ``<``, ``>`` and ``&``,
    plus a trailing newline.
    """

    name = "murex"

    def hook(self) -> str:
        return """event: onPrompt direnv_hook=before {
	"{{.SelfPath}}" export murex -> set exports
	if { $exports != "" } {
		$exports -> :json: formap key value {
			if { is-null value } then {
				!export "$key"
			} else {
				$value -> export "$key"
			}
		}
	}
}"""

    @staticmethod
    def _json_document(items: dict[str, str | None]) -> str:
        import json

        body = json.dumps(
            dict(sorted(items.items())),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        for char, escape in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026")):
            body = body.replace(char, escape)
        return body + "\n"

    def export(self, export: dict[str, str | None]) -> str:
        return self._json_document(export)

    def dump(self, env: dict[str, str]) -> str:
        return self._json_document(env)


