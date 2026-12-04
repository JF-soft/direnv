"""Tcsh adapter."""

from .base import (
    ACK,
    AMPERSTAND,
    BACKSLASH,
    BACKTICK,
    CLOSE_BRACKET,
    CR,
    DEL,
    DOUBLE_QUOTE,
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
        # Port of the upstream fix (direnv/direnv#1672, fork branch
        # fix-tcsh-escape): tcsh interprets \t, \n and \r only inside double
        # quotes, passes raw bytes through untouched, and treats a bare
        # backslash as escaping the next character, so control and non-ASCII
        # bytes are emitted raw between their own double quotes and a
        # literal double quote is backslash-escaped. Byte-level evidence in
        # tools/tcsh-escape-check.sh and issue #16. The work happens on the
        # value's own bytes and the result carries surrogates, so the raw
        # bytes survive the text stream (main reconfigures stdout/stderr
        # with surrogateescape).
        if value == "":
            return "''"
        out = bytearray()
        for char in value.encode("utf-8", "surrogateescape"):
            if char == ACK:
                out += b'"' + bytes([char]) + b'"'
            elif char == TAB:
                out += b'"\\t"'
            elif char == LF:
                out += b'"\\n"'
            elif char == CR:
                out += b'"\\r"'
            elif char == SPACE:
                out += b"\\ "
            elif char == DOUBLE_QUOTE:
                out += b'\\"'
            elif char <= US:
                out += b'"' + bytes([char]) + b'"'
            elif char <= AMPERSTAND:
                out += b'"' + bytes([char]) + b'"'
            elif char == SINGLE_QUOTE:
                out += b"\\'"
            elif char <= PLUS:
                out += b'"' + bytes([char]) + b'"'
            elif char <= NINE:
                out += bytes([char])
            elif char <= QUESTION:
                out += b'"' + bytes([char]) + b'"'
            elif char <= UPPERCASE_Z:
                out += bytes([char])
            elif char == OPEN_BRACKET:
                out += b'"' + bytes([char]) + b'"'
            elif char == BACKSLASH:
                out += b"\\\\"
            elif char == UNDERSCORE:
                out += bytes([char])
            elif char <= LOWERCASE_Z:
                out += bytes([char])
            elif char <= CLOSE_BRACKET:
                out += b'"' + bytes([char]) + b'"'
            elif char <= BACKTICK:
                out += b'"' + bytes([char]) + b'"'
            elif char <= TILDE:
                out += b'"' + bytes([char]) + b'"'
            elif char == DEL:
                out += b'"' + bytes([char]) + b'"'
            else:
                out += b'"' + bytes([char]) + b'"'
        return out.decode("utf-8", "surrogateescape")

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
