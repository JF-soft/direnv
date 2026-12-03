"""Tcsh adapter."""

from .base import (
    AMPERSTAND,
    BACKSLASH,
    BACKTICK,
    CLOSE_BRACKET,
    CR,
    DEL,
    LF,
    LOWERCASE_Z,
    NINE,
    OPEN_BRACKET,
    PLUS,
    QUESTION,
    SINGLE_QUOTE,
    SPACE,
    Shell,
    TAB,
    TILDE,
    UPPERCASE_Z,
    US,
    UNDERSCORE,
)


class TcshShell(Shell):
    name = "tcsh"

    @staticmethod
    def escape(value: str) -> str:
        if value == "":
            return "''"
        out = []
        for char in value.encode("utf-8", "surrogateescape"):
            if char == TAB:
                out.append("\\t")
            elif char == LF:
                out.append("\\n")
            elif char == CR:
                out.append("\\r")
            elif char == SPACE:
                out.append("\\ ")
            elif char <= US:
                out.append("\\x%02x" % char)
            elif char <= AMPERSTAND:
                out.append('"' + chr(char) + '"')
            elif char == SINGLE_QUOTE:
                out.append("\\'")
            elif char <= PLUS:
                out.append('"' + chr(char) + '"')
            elif char <= NINE:
                out.append(chr(char))
            elif char <= QUESTION:
                out.append('"' + chr(char) + '"')
            elif char <= UPPERCASE_Z:
                out.append(chr(char))
            elif char == OPEN_BRACKET:
                out.append('"' + chr(char) + '"')
            elif char == BACKSLASH:
                out.append("\\\\")
            elif char == UNDERSCORE:
                out.append(chr(char))
            elif char <= LOWERCASE_Z:
                out.append(chr(char))
            elif char <= CLOSE_BRACKET:
                out.append('"' + chr(char) + '"')
            elif char <= BACKTICK:
                out.append('"' + chr(char) + '"')
            elif char <= TILDE:
                out.append('"' + chr(char) + '"')
            elif char == DEL:
                out.append("\\x%02x" % char)
            else:
                out.append("\\x%02x" % char)
        return "".join(out)

    def hook(self) -> str:
        return "alias precmd 'eval `{{.SelfPath}} export tcsh`'"

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if value is None:
                out.append(f"unsetenv {self.escape(key)} ;")
            elif key == "PATH":
                paths = " ".join(self.escape(part) for part in value.split(":"))
                out.append(f"set path = ( {paths} );")
            else:
                out.append(f"setenv {self.escape(key)} {self.escape(value)} ;")
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        return self.export({k: v for k, v in env.items()})


