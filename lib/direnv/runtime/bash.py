"""Bash evaluation runtime: standard library lookup and shell escaping."""

from __future__ import annotations

import os

from ..core.authorization import DENIED, NOT_ALLOWED, NOT_ALLOWED_MESSAGE
from ..core.constants import DIRENV_DIFF, DIRENV_DIR, DIRENV_FILE, DIRENV_WATCHES
from ..core.environment import build_env_diff, to_go_env
from ..core.errors import DirenvError

# lib/direnv/runtime/bash.py -> lib/, the directory of the public entry point.
# Keeping this as the base preserves the lookup of stdlib.sh in both the
# checkout (repo root) and the installed layout (/usr/share/direnv).
_here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))


def stdlib_text() -> str:
    """Locate and read stdlib.sh next to the program or in its installation."""
    here = _here
    candidates = [
        os.environ.get("DIRENV_STDLIB", ""),
        os.path.join(here, "stdlib.sh"),
        os.path.join(os.path.dirname(here), "stdlib.sh"),
        "/usr/share/direnv/stdlib.sh",
        "/usr/local/share/direnv/stdlib.sh",
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            with open(candidate, "r", encoding="utf-8") as fh:
                return fh.read()
    raise DirenvError("could not find stdlib.sh")


def stdlib_file(config: "Config") -> "tuple[str, bool]":
    """Return a path to the stdlib with the self path substituted, and
    whether the caller must delete it.

    The substituted copy lives in direnv's cache directory and is rewritten
    atomically only when its content changes, so evaluating an .envrc does
    not spawn a second Python process (``direnv stdlib``). That process is
    cheap on Linux but significant under MSYS2, where the upstream
    process-fork test allows only one second. Falls back to a temporary file
    when the cache directory is not usable (the caller then deletes it).
    """
    text = stdlib_text().replace('"$(command -v direnv)"', bash_escape(config.self_path), 1)
    import tempfile

    try:
        os.makedirs(config.cache_dir, mode=0o755, exist_ok=True)
        path = os.path.join(config.cache_dir, "stdlib.sh")
        if _file_has_content(path, text):
            return path, False
        fd, tmp_path = tempfile.mkstemp(prefix="direnv-stdlib-", suffix=".sh", dir=config.cache_dir)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp_path, path)
        return path, False
    except OSError:
        fd, path = tempfile.mkstemp(prefix="direnv-stdlib-", suffix=".sh")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        return path, True


def _file_has_content(path: str, text: str) -> bool:
    try:
        with open(path, "r", encoding="utf-8", newline="") as fh:
            return fh.read() == text
    except OSError:
        return False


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

    def load(self, rc: "RC", previous_env: dict[str, str]):
        """Evaluate ``rc`` and return (environment, error)."""
        config = rc.config
        new_env = dict(previous_env)
        new_env[DIRENV_WATCHES] = rc.times.marshal()
        err: Exception | None = None
        stdlib_path: str | None = None
        stdlib_is_temp = False

        try:
            status = rc.allowed()
            if status == NOT_ALLOWED:
                err = DirenvError(NOT_ALLOWED_MESSAGE % rc.path)
                return new_env, err
            if status == DENIED:
                return new_env, None

            import json
            import subprocess

            fn = "dotenv" if os.path.basename(rc.path) == ".env" else "source_env"
            prelude = "set -euo pipefail && " if config.strict_env else ""
            rc_path = rc.path.replace("\\", "/")
            stdlib_path, stdlib_is_temp = stdlib_file(config)
            arg = (
                f"{prelude}source {bash_escape(stdlib_path)} && "
                f"__main__ {fn} {bash_escape(rc_path)}"
            )

            stdin = subprocess.DEVNULL if config.disable_stdin else None
            try:
                proc = subprocess.Popen(
                    [config.bash_path, "-c", arg],
                    cwd=config.work_dir,
                    env=to_go_env(new_env),
                    stdin=stdin,
                    stdout=subprocess.PIPE,
                    stderr=None,
                )
            except OSError as exc:
                err = exc
                return new_env, err

            buf = bytearray()
            assert proc.stdout is not None
            while True:
                line = proc.stdout.readline()
                buf.extend(line)
                if not line or line == b"}\n":
                    break
            proc.stdout.close()
            return_code = proc.wait()

            if return_code == 0 and buf:
                try:
                    parsed = json.loads(buf.decode("utf-8"))
                    if isinstance(parsed, dict) and all(
                        isinstance(v, str) for v in parsed.values()
                    ):
                        new_env = parsed
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    err = exc
            elif return_code != 0:
                err = DirenvError(f"failed to load {rc.path} (exit code {return_code})")

            return new_env, err
        finally:
            if stdlib_path is not None and stdlib_is_temp:
                try:
                    os.unlink(stdlib_path)
                except OSError:
                    pass
            # Record the context even if loading was denied or failed.
            new_env[DIRENV_DIR] = "-" + os.path.dirname(rc.path)
            new_env[DIRENV_FILE] = rc.path
            new_env[DIRENV_DIFF] = build_env_diff(previous_env, new_env).serialize()
