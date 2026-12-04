"""Common shell adapter contract and shared escape constants."""

from __future__ import annotations

from ..core.errors import DirenvError


# Character codes used by the shell escape helpers.
ACK = 6
TAB = 9
LF = 10
CR = 13
US = 31
SPACE = 32
DOUBLE_QUOTE = 34
AMPERSTAND = 38
SINGLE_QUOTE = 39
PLUS = 43
NINE = 57
QUESTION = 63
UPPERCASE_Z = 90
OPEN_BRACKET = 91
BACKSLASH = 92
UNDERSCORE = 95
CLOSE_BRACKET = 93
BACKTICK = 96
LOWERCASE_Z = 122
TILDE = 126
DEL = 127


class Shell:
    name = "shell"
    hook_only = False

    def hook(self) -> str:
        raise DirenvError("this feature is not supported")

    @staticmethod
    def quote(value: str) -> str:
        """Quote a literal for this adapter's shell syntax."""
        import shlex

        return shlex.quote(value)

    def export(self, export: dict[str, str | None]) -> str:
        raise NotImplementedError

    def dump(self, env: dict[str, str]) -> str:
        raise NotImplementedError
