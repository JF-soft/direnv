"""Effective configuration and executable path resolution."""

from __future__ import annotations

import os
import sys
from typing import TYPE_CHECKING

from .authorization import RC, find_rc
from .constants import (
    DEFAULT_LOG_FORMAT,
    DIRENV_BASH,
    DIRENV_CONFIG,
    DIRENV_DIFF,
    DIRENV_EXE_PATH,
    DIRENV_FILE,
    DIRENV_LOG_FORMAT,
    DIRENV_POSIX_SH,
    DIRENV_RUNTIME,
    DIRENV_WATCHES,
)
from .environment import load_env_diff
from .errors import DirenvError
from .logging import log_debug, log_error
from .paths import look_path, parse_duration, xdg_cache_dir, xdg_config_dir, xdg_data_dir

if TYPE_CHECKING:
    from ..runtime.interface import Runtime


def self_path() -> str:
    """Absolute executable path, resolving symbolic links."""
    override = os.environ.get(DIRENV_EXE_PATH, "")
    if override:
        return override.replace("\\", "/")
    arg = sys.argv[0] if sys.argv else "direnv"
    if not os.path.isabs(arg) and os.sep not in arg and (os.altsep is None or os.altsep not in arg):
        found = look_path(arg, os.environ.get("PATH", ""))
        if found:
            arg = found
    return os.path.realpath(arg).replace("\\", "/")


class Config:
    def __init__(self, env: dict[str, str]):
        self.env = env
        self.work_dir = os.getcwd()
        self.conf_dir = env.get(DIRENV_CONFIG, "") or xdg_config_dir(env, "direnv")
        if not self.conf_dir:
            raise DirenvError("could not find a configuration directory for direnv")
        self.self_path = self_path()
        self.warn_timeout = 5.0
        self.log_format = env.get(DIRENV_LOG_FORMAT, DEFAULT_LOG_FORMAT)
        self.log_color = env.get("TERM") != "dumb"
        self.log_filter: re.Pattern[str] | None = None
        self.hide_env_diff = False
        self.disable_stdin = False
        self.strict_env = False
        self.load_dotenv = False
        self._bash_path = ""
        self._posix_path = ""
        self.runtime_name = env.get(DIRENV_RUNTIME, "") or "bash"
        self._runtime: Runtime | None = None
        self._runtime_identity: str | None = None
        self._path_env = env.get("PATH", "")
        self.rc_file = env.get(DIRENV_FILE, "")
        self.whitelist_prefix: list[str] = []
        self.whitelist_exact: dict[str, bool] = {}

        self.cache_dir = xdg_cache_dir(env, "direnv")
        self.data_dir = xdg_data_dir(env, "direnv")
        if not self.cache_dir:
            raise DirenvError("could not find a cache directory for direnv")
        if not self.data_dir:
            raise DirenvError("could not find a data directory for direnv")

        self.toml_path = os.path.join(self.conf_dir, "direnv.toml")
        if not os.path.exists(self.toml_path):
            self.toml_path = os.path.join(self.conf_dir, "config.toml")
            if not os.path.exists(self.toml_path):
                self.toml_path = ""

        if self.toml_path:
            self._load_toml()

        timeout_text = env.get("DIRENV_WARN_TIMEOUT", "")
        if timeout_text:
            parsed = parse_duration(timeout_text)
            if parsed is not None:
                self.warn_timeout = parsed
            else:
                log_error(self, "invalid DIRENV_WARN_TIMEOUT: " + timeout_text)

        if not self._bash_path and env.get(DIRENV_BASH):
            self._bash_path = env[DIRENV_BASH]

    @property
    def bash_path(self) -> str:
        """Resolve bash on first use: most commands never need it."""
        if not self._bash_path:
            self._bash_path = look_path("bash", self._path_env) or ""
            if not self._bash_path:
                raise DirenvError("can't find bash")
        return self._bash_path

    @property
    def posix_path(self) -> str:
        """Resolve the POSIX interpreter on first use: most commands never need it."""
        if not self._posix_path:
            configured = self.env.get(DIRENV_POSIX_SH, "")
            self._posix_path = configured or look_path("dash", self._path_env) or ""
            if not self._posix_path:
                raise DirenvError("can't find dash")
        return self._posix_path

    @property
    def runtime(self) -> Runtime:
        """Resolve the evaluator through the runtime contract on first use."""
        if self._runtime is None:
            from direnv.runtime.registry import runtime_for

            self._runtime = runtime_for(self.runtime_name)
        return self._runtime

    @runtime.setter
    def runtime(self, value: Runtime) -> None:
        """Allow a caller to supply an evaluator that satisfies the contract."""
        self._runtime = value
        self._runtime_identity = None

    @property
    def runtime_identity(self) -> str:
        """The effective runtime and library version, cached on first use."""
        if self._runtime_identity is None:
            runtime = self.runtime
            self._runtime_identity = f"{runtime.identifier}:{runtime.library_version}"
        return self._runtime_identity

    def _load_toml(self) -> None:
        try:
            import tomllib
        except ImportError as exc:  # pragma: no cover - Python < 3.11
            raise DirenvError("Python 3.11 or newer is required to read direnv.toml") from exc

        try:
            with open(self.toml_path, "rb") as fh:
                conf = tomllib.load(fh)
        except Exception as exc:  # noqa: BLE001
            raise DirenvError(f"LoadConfig() failed to parse {self.toml_path}: {exc}") from exc

        global_conf = dict(conf)
        if isinstance(conf.get("global"), dict):
            global_conf.update(conf["global"])

        if DIRENV_LOG_FORMAT not in self.env:
            log_fmt = global_conf.get("log_format", "")
            if log_fmt:
                if log_fmt == "-":
                    log_fmt = ""
                self.log_format = log_fmt

        log_filter = global_conf.get("log_filter", "")
        if log_filter:
            import re

            try:
                self.log_filter = re.compile(log_filter)
            except re.error as exc:
                raise DirenvError(f"error in log filter: {exc}") from exc

        self.hide_env_diff = bool(global_conf.get("hide_env_diff", False))
        self.disable_stdin = bool(global_conf.get("disable_stdin", False))
        self.strict_env = bool(global_conf.get("strict_env", False))
        self.load_dotenv = bool(global_conf.get("load_dotenv", False))
        self._bash_path = str(global_conf.get("bash_path", "") or "")

        warn_timeout = global_conf.get("warn_timeout")
        if isinstance(warn_timeout, str):
            parsed = parse_duration(warn_timeout)
            if parsed is not None:
                self.warn_timeout = parsed

        whitelist = conf.get("whitelist", {}) or {}
        for path in whitelist.get("prefix", []) or []:
            self.whitelist_prefix.append(self._expand_tilde(str(path)))
        for path in whitelist.get("exact", []) or []:
            path = str(path)
            if not path.endswith("/.envrc") and not path.endswith("/.env"):
                path = os.path.join(path, ".envrc")
            self.whitelist_exact[self._expand_tilde(path)] = True

    @staticmethod
    def _expand_tilde(path: str) -> str:
        if path.startswith("~/"):
            home = os.path.expanduser("~")
            return os.path.join(home, path[2:])
        return path

    def allow_dir(self) -> str:
        return os.path.join(self.data_dir, "allow")

    def deny_dir(self) -> str:
        return os.path.join(self.data_dir, "deny")

    def allowed_required_dir(self) -> str:
        return os.path.join(self.data_dir, "allowed-required")

    def loaded_rc(self) -> "RC" | None:
        path = self.env.get(DIRENV_FILE, "")
        if not path:
            log_debug("RCFile is blank - loadedRC is nil")
            return None
        try:
            return RC.from_env(path, self.env.get(DIRENV_WATCHES, ""), self)
        except Exception:  # noqa: BLE001 - like direnv, ignore failures here
            return None

    def env_from_rc(self, path: str, previous_env: dict[str, str]):
        rc = RC.from_path(path, self)
        return rc.load(previous_env)

    def find_rc(self) -> "RC" | None:
        return find_rc(self.work_dir, self)

    def revert(self, env: dict[str, str]) -> dict[str, str]:
        diff_text = env.get(DIRENV_DIFF, "")
        if not diff_text:
            return dict(env)
        diff = load_env_diff(diff_text)
        return diff.reverse().patch(env)
