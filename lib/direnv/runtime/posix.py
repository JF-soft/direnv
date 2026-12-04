"""POSIX sh evaluation runtime."""

from __future__ import annotations

import os
import shlex
from typing import TYPE_CHECKING

from ..core.constants import DIRENV_EXE_PATH, DIRENV_WATCHES
from ..core.environment import to_go_env
from ..core.errors import DirenvError
from ..core.watches import FileTimes
from .dump import preserve_non_shell_keys, read_export_dump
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
        new_env = dict(initial_env)
        new_env[DIRENV_EXE_PATH] = config.self_path
        err: Exception | None = None
        stdlib_path: str | None = None
        stdlib_is_temp = False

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
        new_env["DIRENV_PROTO_DUMP_FORMAT"] = "export"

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
            try:
                parsed = read_export_dump(dump_path)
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

            # PROTOTYPE: preserve watches from commands still using the
            # original protocol, such as watch-dir.
            if parsed is not None and parsed.get(DIRENV_WATCHES):
                dumped = FileTimes.unmarshal(parsed[DIRENV_WATCHES])
                for item in dumped.list:
                    rc.times.new_time(item.path, item.modtime, item.exists)
            new_env[DIRENV_WATCHES] = rc.times.marshal()
            return new_env, err
        finally:
            for prototype_path in (watch_path, dump_path):
                if os.environ.get("DIRENV_PROTO_KEEP"):
                    continue
                try:
                    os.unlink(prototype_path)
                except OSError:
                    pass
            if stdlib_path is not None and stdlib_is_temp:
                try:
                    os.unlink(stdlib_path)
                except OSError:
                    pass
