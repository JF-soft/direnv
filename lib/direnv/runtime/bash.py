"""Bash evaluation runtime: shell escaping and evaluation."""

from __future__ import annotations

import os

from ..core.environment import to_go_env
from ..core.errors import DirenvError
from .channel import DumpFormat, EvaluationChannel
from .stdlib import stdlib_file, stdlib_text


def _stdlib_file(config: "Config") -> "tuple[str, bool]":
    """Return the stdlib path with the self executable path substituted."""
    text = stdlib_text().replace('"$(command -v direnv)"', bash_escape(config.self_path), 1)
    return stdlib_file(config, "stdlib.sh", text)


# ---------------------------------------------------------------------------
# Escaping for bash
# ---------------------------------------------------------------------------

ACK = 6
TAB = 9
LF = 10
CR = 13
US = 31
SPACE = 32
AMPERSTAND = 38
SINGLE_QUOTE = 39
STAR = 42
PLUS = 43
NINE = 57
COLON = 58
EQUALS = 61
QUESTION = 63
UPPERCASE_Z = 90
OPEN_BRACKET = 91
BACKSLASH = 92
UNDERSCORE = 95
CLOSE_BRACKET = 93
BACKTICK = 96
LOWERCASE_Z = 122
OPEN_CURLY_BRACE = 123
CLOSE_CURLY_BRACE = 125
TILDE = 126
DEL = 127


def bash_escape(value: str) -> str:
    """Escape a string for safe use in bash."""
    if value == "":
        return "''"
    raw = value.encode("utf-8", "surrogateescape")
    out: list[str] = []
    escape = False

    for char in raw:
        if char == ACK:
            escape = True
            out.append("\\x%02x" % char)
        elif char == TAB:
            escape = True
            out.append("\\t")
        elif char == LF:
            escape = True
            out.append("\\n")
        elif char == CR:
            escape = True
            out.append("\\r")
        elif char <= US:
            escape = True
            out.append("\\x%02x" % char)
        elif char <= AMPERSTAND:
            escape = True
            out.append(chr(char))
        elif char == SINGLE_QUOTE:
            escape = True
            out.append("\\'")
        elif char <= PLUS:
            escape = True
            out.append(chr(char))
        elif char <= NINE:
            out.append(chr(char))
        elif char <= QUESTION:
            escape = True
            out.append(chr(char))
        elif char <= UPPERCASE_Z:
            out.append(chr(char))
        elif char == OPEN_BRACKET:
            escape = True
            out.append(chr(char))
        elif char == BACKSLASH:
            escape = True
            out.append("\\\\")
        elif char == UNDERSCORE:
            out.append(chr(char))
        # Upstream's BashEscape quotes lowercase letters too: its switch has no
        # lowercase branch (internal/cmd/shell_bash.go:148-195). Do not add one
        # here; LOWERCASE_Z is used only by the tcsh adapter.
        elif char <= CLOSE_BRACKET:
            escape = True
            out.append(chr(char))
        elif char <= BACKTICK:
            escape = True
            out.append(chr(char))
        elif char <= TILDE:
            escape = True
            out.append(chr(char))
        elif char == DEL:
            escape = True
            out.append("\\x%02x" % char)
        else:
            escape = True
            out.append("\\x%02x" % char)

    result = "".join(out)
    if escape:
        return "$'" + result + "'"
    return result


class BashRuntime:
    """Evaluate an authorized Configuration file with Bash and stdlib.sh."""

    identifier = "bash"

    @property
    def library_version(self) -> str:
        """Identify the standard library that affects evaluation."""
        import hashlib

        try:
            text = stdlib_text()
            try:
                text += stdlib_text("stdlib_overlay.sh")
            except DirenvError:
                pass
        except DirenvError:
            return "unknown"
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    def load(self, rc: "RC", initial_env: dict[str, str]):
        """Evaluate ``rc`` from the prepared env and return (env, error)."""
        config = rc.config
        channel = EvaluationChannel(config, DumpFormat.NUL)
        new_env = channel.prepare_env(initial_env)
        err: Exception | None = None
        stdlib_path: str | None = None
        stdlib_is_temp = False
        overlay_path: str | None = None
        overlay_is_temp = False

        try:
            import subprocess

            fn = "dotenv" if os.path.basename(rc.path) == ".env" else "source_env"
            prelude = "set -euo pipefail && " if config.strict_env else ""
            rc_path = rc.path.replace("\\", "/")
            stdlib_path, stdlib_is_temp = _stdlib_file(config)
            overlay_path, overlay_is_temp = stdlib_file(
                config, "stdlib_overlay.sh", stdlib_text("stdlib_overlay.sh")
            )
            arg = (
                f"{prelude}source {bash_escape(stdlib_path)} && "
                f"source {bash_escape(overlay_path)} && "
                f"__main__ {fn} {bash_escape(rc_path)}"
            )

            stdin = subprocess.DEVNULL if config.disable_stdin else None
            try:
                proc = subprocess.Popen(
                    [config.bash_path, "-c", arg],
                    cwd=config.work_dir,
                    env=to_go_env(new_env),
                    stdin=stdin,
                    stdout=subprocess.DEVNULL,
                    stderr=None,
                )
            except OSError as exc:
                err = exc
                return new_env, err

            return_code = proc.wait()
            parsed, parse_error = channel.read(rc, initial_env)

            if return_code == 0:
                if parsed is not None:
                    new_env = parsed
                elif parse_error is not None:
                    err = parse_error
            else:
                err = DirenvError(f"failed to load {rc.path} (exit code {return_code})")

            return new_env, err
        finally:
            channel.cleanup()
            if overlay_path is not None and overlay_is_temp:
                try:
                    os.unlink(overlay_path)
                except OSError:
                    pass
            if stdlib_path is not None and stdlib_is_temp:
                try:
                    os.unlink(stdlib_path)
                except OSError:
                    pass
