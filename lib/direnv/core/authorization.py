"""Configuration file authorization and discovery."""

from __future__ import annotations

import os

from .constants import (
    DIRENV_DIFF,
    DIRENV_DIR,
    DIRENV_FILE,
    DIRENV_WATCHES,
)
from .environment import build_env_diff
from .errors import DirenvError
from .paths import file_hash, find_env_up, path_hash, touch
from .watches import FileTimes

ALLOWED = "Allowed"
NOT_ALLOWED = "NotAllowed"
DENIED = "Denied"
ALLOW_STATUS_NUMBER = {ALLOWED: 0, NOT_ALLOWED: 1, DENIED: 2}

NOT_ALLOWED_MESSAGE = "%s is blocked. Run `direnv allow` to approve its content"


class RC:
    def __init__(
        self, path: str, allow_path: str, deny_path: str, times: FileTimes, config: "Config"
    ):
        self.path = path
        self.allow_path = allow_path
        self.deny_path = deny_path
        self.times = times
        self.config = config

    @classmethod
    def from_path(cls, path: str, config: "Config") -> "RC":
        file_hash(path)  # validate that the file exists and is readable
        allow_path = os.path.join(config.allow_dir(), file_hash(path))
        deny_path = os.path.join(config.deny_dir(), path_hash(path))
        times = FileTimes()
        times.update(path)
        times.update(allow_path)
        times.update(deny_path)
        return cls(path, allow_path, deny_path, times, config)

    @classmethod
    def from_env(cls, path: str, marshalled_times: str, config: "Config") -> "RC":
        allow_path = os.path.join(config.allow_dir(), file_hash(path))
        times = FileTimes.unmarshal(marshalled_times)
        deny_path = os.path.join(config.deny_dir(), path_hash(path))
        return cls(path, allow_path, deny_path, times, config)

    def allow(self) -> None:
        if not self.allow_path:
            raise DirenvError("cannot allow empty path")
        os.makedirs(os.path.dirname(self.allow_path), mode=0o755, exist_ok=True)
        with open(self.allow_path, "w", encoding="utf-8") as fh:
            fh.write(self.path + "\n")
            fh.write(f"runtime={self.config.runtime_identity}\n")
        self.times.update(self.allow_path)
        if os.path.exists(self.deny_path):
            os.remove(self.deny_path)

    def deny(self) -> None:
        os.makedirs(os.path.dirname(self.deny_path), mode=0o755, exist_ok=True)
        with open(self.deny_path, "w", encoding="utf-8") as fh:
            fh.write(self.path + "\n")
        if os.path.exists(self.allow_path):
            os.remove(self.allow_path)

    def _allow_matches_runtime(self) -> bool:
        """Check that the authorization was granted for the effective runtime.

        Older allow files have no identity line and remain valid only for the
        traditional Bash runtime, so existing authorizations keep working.
        """
        try:
            with open(self.allow_path, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except OSError:
            return False
        if len(lines) < 2:
            return self.config.runtime.identifier == "bash"
        return lines[1] == f"runtime={self.config.runtime_identity}"

    def allowed(self) -> str:
        if os.path.exists(self.deny_path):
            return DENIED
        if os.path.exists(self.allow_path):
            if self._allow_matches_runtime():
                return ALLOWED
            return NOT_ALLOWED

        path = os.path.abspath(self.path)
        if self.config.whitelist_exact.get(path):
            return ALLOWED
        for prefix in self.config.whitelist_prefix:
            if path.startswith(prefix):
                return ALLOWED
        return NOT_ALLOWED

    def touch(self) -> None:
        touch(self.path)

    def prepare_env(self, previous_env: dict[str, str]) -> dict[str, str]:
        """Seed the evaluation environment with the current watch registry."""
        env = dict(previous_env)
        env[DIRENV_WATCHES] = self.times.marshal()
        return env

    def record_context(self, previous_env: dict[str, str], new_env: dict[str, str]) -> None:
        """Record the RC context and diff in the resulting environment.

        Watches are not touched here: evaluation may have added files to the
        registry, and that result must survive into the diff.
        """
        new_env[DIRENV_DIR] = "-" + os.path.dirname(self.path)
        new_env[DIRENV_FILE] = self.path
        new_env[DIRENV_DIFF] = build_env_diff(previous_env, new_env).serialize()

    def load(self, previous_env: dict[str, str]):
        """Load the RC and return (environment, error).

        Authorization is decided here, before evaluation. Like direnv, if
        execution fails the partial environment is returned with the context
        already recorded, so the caller can emit a diff and avoid retrying on
        every prompt. An authorized RC is evaluated through the runtime
        contract selected by the core; the core does not know which
        interpreter is used.
        """
        status = self.allowed()
        if status == DENIED:
            new_env = self.prepare_env(previous_env)
            self.record_context(previous_env, new_env)
            return new_env, None
        if status == NOT_ALLOWED:
            new_env = self.prepare_env(previous_env)
            self.record_context(previous_env, new_env)
            return new_env, DirenvError(NOT_ALLOWED_MESSAGE % self.path)

        new_env, err = self.config.runtime.load(self, self.prepare_env(previous_env))
        self.record_context(previous_env, new_env)
        return new_env, err


def find_rc(wd: str, config: "Config") -> "RC | None":
    rc_path = find_env_up(wd, config.load_dotenv)
    if not rc_path:
        return None
    return RC.from_path(rc_path, config)
