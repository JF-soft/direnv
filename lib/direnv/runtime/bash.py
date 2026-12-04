"""Bash evaluation runtime: shell escaping and evaluation."""

from __future__ import annotations

import os

from ..core.constants import DIRENV_WATCHES
from ..core.environment import to_go_env
from ..core.errors import DirenvError
from ..core.watches import FileTimes
from .dump import preserve_non_shell_keys, read_nul_dump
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
        new_env = dict(initial_env)
        err: Exception | None = None
        stdlib_path: str | None = None
        stdlib_is_temp = False
        overlay_path: str | None = None
        overlay_is_temp = False

        # PROTOTYPE (proto-watch-protocol): fixed cache paths avoid importing
        # tempfile and shutil during evaluation.
        os.makedirs(config.cache_dir, exist_ok=True)
        watch_path = os.path.join(config.cache_dir, "direnv-proto-watch-%d" % os.getpid())
        dump_path = os.path.join(config.cache_dir, "direnv-proto-dump-%d" % os.getpid())
        for prototype_path in (watch_path, dump_path):
            with open(prototype_path, "w", encoding="utf-8"):
                pass
        new_env["DIRENV_PROTO_WATCH_FILE"] = watch_path
        new_env["DIRENV_PROTO_DUMP_FILE"] = dump_path
        new_env["DIRENV_PROTO_DUMP_FORMAT"] = "nul"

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
            try:
                parsed = read_nul_dump(dump_path)
                parse_error = None
            except (OSError, ValueError) as exc:
                parsed = None
                parse_error = exc
            if parsed is not None:
                parsed = preserve_non_shell_keys(parsed, initial_env)

            # PROTOTYPE: feed the collected paths into the core watch registry.
            with open(watch_path, "rb") as pending:
                data = pending.read()
            for raw_path in data.split(b"\0"):
                if raw_path:
                    rc.times.update(raw_path.decode("utf-8", "surrogateescape"))
            new_env[DIRENV_WATCHES] = rc.times.marshal()

            if return_code == 0:
                if parsed is not None:
                    new_env = parsed
                elif parse_error is not None:
                    err = parse_error
            else:
                err = DirenvError(f"failed to load {rc.path} (exit code {return_code})")

            # PROTOTYPE: keep watches added by commands that still use the
            # original protocol, such as watch-dir.
            if parsed is not None and parsed.get(DIRENV_WATCHES):
                dumped = FileTimes.unmarshal(parsed[DIRENV_WATCHES])
                for item in dumped.list:
                    rc.times.new_time(item.path, item.modtime, item.exists)
            new_env[DIRENV_WATCHES] = rc.times.marshal()

            return new_env, err
        finally:
            for prototype_path in (watch_path, dump_path):
                try:
                    os.unlink(prototype_path)
                except OSError:
                    pass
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
