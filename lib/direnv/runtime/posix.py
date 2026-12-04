"""POSIX sh evaluation runtime."""

from __future__ import annotations

import os
import shlex
from typing import TYPE_CHECKING

from ..core.constants import DIRENV_EXE_PATH
from ..core.environment import to_go_env
from ..core.errors import DirenvError
from .channel import DumpFormat, EvaluationChannel
from .stdlib import stdlib_file, stdlib_text

if TYPE_CHECKING:
    from ..core.authorization import RC
    from ..core.configuration import Config


class PosixRuntime:
    """Evaluate an authorized Configuration file with a POSIX sh interpreter."""

    identifier = "posix"

    @property
    def library_version(self) -> str:
        """Identify the POSIX library that affects evaluation."""
        import hashlib

        try:
            text = stdlib_text("stdlib_posix.sh")
        except DirenvError:
            return "unknown"
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    def load(self, rc: "RC", initial_env: dict[str, str]):
        """Evaluate ``rc`` from the prepared env and return (env, error)."""
        config: "Config" = rc.config
        channel = EvaluationChannel(config, DumpFormat.EXPORT)
        new_env = channel.prepare_env(initial_env)
        new_env[DIRENV_EXE_PATH] = config.self_path
        err: Exception | None = None
        stdlib_path: str | None = None
        stdlib_is_temp = False

        try:
            import subprocess

            text = stdlib_text("stdlib_posix.sh")
            stdlib_path, stdlib_is_temp = stdlib_file(config, "stdlib_posix.sh", text)
            fn = "dotenv" if os.path.basename(rc.path) == ".env" else "source_env"
            rc_path = rc.path.replace("\\", "/")
            arg = (
                f". {shlex.quote(stdlib_path)} && __main__ {shlex.quote(fn)} {shlex.quote(rc_path)}"
            )
            stdin = subprocess.DEVNULL if config.disable_stdin else None
            try:
                proc = subprocess.Popen(
                    [config.posix_path, "-c", arg],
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
            if stdlib_path is not None and stdlib_is_temp:
                try:
                    os.unlink(stdlib_path)
                except OSError:
                    pass
