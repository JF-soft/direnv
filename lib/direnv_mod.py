#!/usr/bin/python3
# -*- coding: utf-8 -*-
#
# direnv — compatible clone written in Python.
#
# This program implements the same protocol as direnv: it does not modify the
# environment of the shell that invokes it, but prints the changes so that the
# shell hook can evaluate them.
#
# MIT license. The stdlib.sh file is reused from upstream/direnv without
# modifications and keeps its copyright notice.
#
# The absolute shebang selects the msys Python under MSYS2, not the native
# MinGW one that /usr/bin/env python3 can find from a UCRT64/MINGW shell (see
# bin/direnv).
#
# Only the Python standard library is used.

from __future__ import annotations

import os
import stat
import sys
import time

VERSION = "2.38.2"

# direnv state variables
DIRENV_CONFIG = "DIRENV_CONFIG"
DIRENV_BASH = "DIRENV_BASH"
DIRENV_DEBUG = "DIRENV_DEBUG"
DIRENV_DISABLE = "DIRENV_DISABLE"
DIRENV_DIR = "DIRENV_DIR"
DIRENV_FILE = "DIRENV_FILE"
DIRENV_WATCHES = "DIRENV_WATCHES"
DIRENV_DIFF = "DIRENV_DIFF"
DIRENV_REQUIRED = "DIRENV_REQUIRED"
DIRENV_LOG_FORMAT = "DIRENV_LOG_FORMAT"
DIRENV_DUMP_FILE_PATH = "DIRENV_DUMP_FILE_PATH"

DEFAULT_LOG_FORMAT = "direnv: %s"
ERROR_COLOR = "\033[31m"
CLEAR_COLOR = "\033[0m"

DEBUGGING = False


class DirenvError(Exception):
    """Controlled direnv error."""


class CheckFailed(Exception):
    """A watched file changed or disappeared."""


# ---------------------------------------------------------------------------
# General utilities
# ---------------------------------------------------------------------------


def env_is_true(env: dict[str, str], key: str) -> bool:
    value = env.get(key, "")
    return value == "1" or value.lower() == "true"


def to_go_env(env: dict[str, str]) -> dict[str, str]:
    """Return the environment in the format expected by subprocess."""
    return {str(k): str(v) for k, v in env.items()}


def each_dir(path: str) -> list[str]:
    """List the given directory and all of its ancestors."""
    path = os.path.abspath(path)
    paths = [path]
    while True:
        parent = os.path.dirname(path)
        if parent == path:
            break
        path = parent
        paths.append(path)
    return paths


def file_exists(path: str) -> bool:
    """Like direnv's fileExists: open the file and require a regular file."""
    try:
        with open(path, "rb"):
            pass
        st = os.stat(path)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode)


def file_hash(path: str) -> str:
    import hashlib

    path = os.path.abspath(path)
    hasher = hashlib.sha256()
    hasher.update((path + "\n").encode("utf-8", "surrogateescape"))
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def path_hash(path: str) -> str:
    import hashlib

    path = os.path.abspath(path)
    hasher = hashlib.sha256()
    hasher.update((path + "\n").encode("utf-8", "surrogateescape"))
    return hasher.hexdigest()


def find_up(search_dir: str, file_names: list[str]) -> str:
    if not search_dir:
        return ""
    for directory in each_dir(search_dir):
        for name in file_names:
            candidate = os.path.join(directory, name)
            if file_exists(candidate):
                return candidate
    return ""


def find_env_up(search_dir: str, load_dotenv: bool) -> str:
    if load_dotenv:
        return find_up(search_dir, [".envrc", ".env"])
    return find_up(search_dir, [".envrc"])


def touch(path: str) -> None:
    now = time.time()
    os.utime(path, (now, now))


def xdg_data_dir(env: dict[str, str], program: str) -> str:
    if env.get("XDG_DATA_HOME"):
        return os.path.join(env["XDG_DATA_HOME"], program)
    if env.get("HOME"):
        return os.path.join(env["HOME"], ".local", "share", program)
    return ""


def xdg_config_dir(env: dict[str, str], program: str) -> str:
    if env.get("XDG_CONFIG_HOME"):
        return os.path.join(env["XDG_CONFIG_HOME"], program)
    if env.get("HOME"):
        return os.path.join(env["HOME"], ".config", program)
    return ""


def xdg_cache_dir(env: dict[str, str], program: str) -> str:
    if env.get("XDG_CACHE_HOME"):
        return os.path.join(env["XDG_CACHE_HOME"], program)
    if env.get("HOME"):
        return os.path.join(env["HOME"], ".cache", program)
    return ""


def parse_duration(text: str) -> float | None:
    """Parse Go-style durations: 500ms, 5s, 1m30s."""
    import re

    units = {
        "ns": 1e-9,
        "us": 1e-6,
        "µs": 1e-6,
        "ms": 1e-3,
        "s": 1.0,
        "m": 60.0,
        "h": 3600.0,
    }
    total = 0.0
    pos = 0
    found = False
    pattern = re.compile(r"([0-9]+(?:\.[0-9]+)?)(ns|us|µs|ms|s|m|h)")
    while pos < len(text):
        match = pattern.match(text, pos)
        if not match:
            return None
        total += float(match.group(1)) * units[match.group(2)]
        pos = match.end()
        found = True
    return total if found else None


def self_path() -> str:
    """Absolute executable path, resolving symbolic links."""
    override = os.environ.get("DIRENV_EXE_PATH", "")
    if override:
        return override.replace("\\", "/")
    arg = sys.argv[0] if sys.argv else "direnv"
    if not os.path.isabs(arg) and os.sep not in arg and (os.altsep is None or os.altsep not in arg):
        found = look_path(arg, os.environ.get("PATH", ""))
        if found:
            arg = found
    return os.path.realpath(arg).replace("\\", "/")


def stdlib_text() -> str:
    """Locate and read stdlib.sh next to the program or in its installation."""
    here = os.path.dirname(os.path.realpath(__file__))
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
    text = stdlib_text().replace(
        '"$(command -v direnv)"', bash_escape(config.self_path), 1
    )
    import tempfile

    try:
        os.makedirs(config.cache_dir, mode=0o755, exist_ok=True)
        path = os.path.join(config.cache_dir, "stdlib.sh")
        if _file_has_content(path, text):
            return path, False
        fd, tmp_path = tempfile.mkstemp(
            prefix="direnv-stdlib-", suffix=".sh", dir=config.cache_dir
        )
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
# gzenv format: json + zlib + base64 URL-safe
# ---------------------------------------------------------------------------


def gzenv_marshal(obj) -> str:
    import base64
    import json
    import zlib

    data = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    compressed = zlib.compress(data)
    return base64.urlsafe_b64encode(compressed).decode("ascii")


def gzenv_unmarshal(text: str):
    import base64
    import json
    import zlib

    text = text.strip()
    if not text:
        raise DirenvError("empty gzenv")
    padded = text + "=" * (-len(text) % 4)
    try:
        data = base64.urlsafe_b64decode(padded.encode("ascii"))
        data = zlib.decompress(data)
        return json.loads(data.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - converted into a direnv error
        raise DirenvError(f"invalid gzenv: {exc}") from exc


# ---------------------------------------------------------------------------
# Escaping for bash
# ---------------------------------------------------------------------------

ACK = 6
TAB = 9
LF = 10
CR = 13
US = 31
SPACE = 32
DOUBLE_QUOTE = 34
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


# ---------------------------------------------------------------------------
# Environment and differences
# ---------------------------------------------------------------------------

IGNORED_KEYS = {
    DIRENV_CONFIG,
    DIRENV_BASH,
    "DIRENV_IN_ENVRC",
    "COMP_WORDBREAKS",
    "PS1",
    "OLDPWD",
    "PWD",
    "SHELL",
    "SHELLOPTS",
    "SHLVL",
    "_",
}


def ignored_env(key: str) -> bool:
    if key.startswith("__fish"):
        return True
    if key.startswith("BASH_FUNC_"):
        return True
    return key in IGNORED_KEYS


class EnvDiff:
    def __init__(self, prev: dict[str, str] | None = None, next_: dict[str, str] | None = None):
        self.prev = dict(prev or {})
        self.next = dict(next_ or {})

    def any(self) -> bool:
        return bool(self.prev) or bool(self.next)

    def to_shell(self, shell: "Shell") -> str:
        export: dict[str, str | None] = {}
        for key in self.prev:
            if key not in self.next:
                export[key] = None
        for key, value in self.next.items():
            export[key] = value
        return shell.export(export)

    def patch(self, env: dict[str, str]) -> dict[str, str]:
        result = dict(env)
        for key in self.prev:
            result.pop(key, None)
        result.update(self.next)
        return result

    def reverse(self) -> "EnvDiff":
        return EnvDiff(self.next, self.prev)

    def serialize(self) -> str:
        return gzenv_marshal({"p": self.prev, "n": self.next})


def build_env_diff(e1: dict[str, str], e2: dict[str, str]) -> EnvDiff:
    diff = EnvDiff()
    for key, value in e1.items():
        if ignored_env(key):
            continue
        if e2.get(key) != value or key not in e2:
            diff.prev[key] = value
    for key, value in e2.items():
        if ignored_env(key):
            continue
        if e1.get(key) != value or key not in e1:
            diff.next[key] = value
    return diff


def load_env_diff(text: str) -> EnvDiff:
    obj = gzenv_unmarshal(text)
    if not isinstance(obj, dict):
        raise DirenvError("invalid DIRENV_DIFF")
    prev = obj.get("p") or {}
    next_ = obj.get("n") or {}
    if not isinstance(prev, dict) or not isinstance(next_, dict):
        raise DirenvError("invalid DIRENV_DIFF")
    return EnvDiff(prev, next_)


def clean_context(env: dict[str, str]) -> None:
    for key in (DIRENV_DIFF, DIRENV_DIR, DIRENV_FILE, DIRENV_DUMP_FILE_PATH, DIRENV_WATCHES):
        env.pop(key, None)


# ---------------------------------------------------------------------------
# File times registry
# ---------------------------------------------------------------------------


class FileTime:
    __slots__ = ("path", "modtime", "exists")

    def __init__(self, path: str, modtime: int = 0, exists: bool = False) -> None:
        self.path = path
        self.modtime = modtime
        self.exists = exists

    def to_dict(self) -> dict:
        return {"path": self.path, "modtime": self.modtime, "exists": self.exists}

    @classmethod
    def from_dict(cls, obj: dict) -> "FileTime":
        return cls(str(obj["path"]), int(obj.get("modtime", 0)), bool(obj.get("exists", False)))

    def check(self) -> None:
        try:
            st = get_latest_stat(self.path)
        except FileNotFoundError:
            if self.exists:
                log_debug(f"Stat Check: {self.path}: gone")
                raise CheckFailed(f'File "{self.path}" is missing (Stat)')
            return
        except OSError:
            raise
        if not self.exists:
            log_debug(f"Check: {self.path}: appeared")
            raise CheckFailed(f'File "{self.path}" newly created')
        if int(st.st_mtime) != self.modtime:
            log_debug(f"Check: {self.path}: stale (stat: {int(st.st_mtime)}, lastcheck: {self.modtime})")
            raise CheckFailed(f'File "{self.path}" has changed')
        log_debug(f"Check: {self.path}: up to date")

    def formatted(self, rel_dir: str) -> str:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.modtime))
        try:
            path = os.path.relpath(self.path, rel_dir)
        except ValueError:
            path = self.path
        return f'"{path}" - {stamp}'


class FileTimes:
    def __init__(self, items: list[FileTime] | None = None):
        self.list: list[FileTime] = list(items or [])

    def update(self, path: str) -> None:
        exists = False
        modtime = 0
        try:
            st = get_latest_stat(path)
            exists = True
            modtime = int(st.st_mtime)
        except FileNotFoundError:
            exists = False
        except OSError:
            raise
        self.new_time(path, modtime, exists)

    def new_time(self, path: str, modtime: int, exists: bool) -> None:
        path = os.path.abspath(path)
        path = os.path.normpath(path)
        for item in self.list:
            if item.path == path:
                item.modtime = int(modtime)
                item.exists = exists
                return
        self.list.append(FileTime(path, int(modtime), exists))

    def check(self) -> None:
        if not self.list:
            raise CheckFailed("Times list is empty")
        for item in self.list:
            item.check()

    def check_one(self, path: str) -> None:
        path = os.path.abspath(path)
        for item in self.list:
            if item.path == path:
                item.check()
                return
        raise CheckFailed(f'File "{path}" is unknown')

    def marshal(self) -> str:
        return gzenv_marshal([item.to_dict() for item in self.list])

    @classmethod
    def unmarshal(cls, text: str) -> "FileTimes":
        obj = gzenv_unmarshal(text)
        if not isinstance(obj, list):
            raise DirenvError("invalid watch list")
        return cls([FileTime.from_dict(item) for item in obj if isinstance(item, dict)])


def get_latest_stat(path: str):
    """Choose between lstat and stat, whichever has the newest mtime."""
    lstat = os.lstat(path)
    try:
        st = os.stat(path)
    except OSError:
        log_debug(f"getLatestStat,Stat: {path}: error")
        raise
    if int(lstat.st_mtime) > int(st.st_mtime):
        return lstat
    return st


# ---------------------------------------------------------------------------
# Message logging
# ---------------------------------------------------------------------------


def setup_logging(env: dict[str, str]) -> None:
    global DEBUGGING
    DEBUGGING = env_is_true(env, DIRENV_DEBUG)


def log_msg(text: str) -> None:
    sys.stderr.write(text + "\n")
    sys.stderr.flush()


def log_debug(message: str) -> None:
    if not DEBUGGING:
        return
    stamp = time.strftime("%H:%M:%S")
    log_msg(f"{stamp} direnv: {message}")


def log_error(config: "Config | None", message: str) -> None:
    if config is not None and config.log_color:
        log_msg(f"{ERROR_COLOR}{DEFAULT_LOG_FORMAT % message}{CLEAR_COLOR}")
    else:
        log_msg(DEFAULT_LOG_FORMAT % message)


def log_status(config: "Config", message: str) -> None:
    if config.log_filter is not None and not config.log_filter.search(message):
        return
    fmt = config.log_format
    if not fmt:
        return
    if config.log_color:
        fmt = CLEAR_COLOR + fmt
    try:
        text = fmt % message
    except (TypeError, ValueError):
        text = fmt + message
    log_msg(text)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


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
        except Exception:  # noqa: BLE001 - igual que direnv, se ignora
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


# ---------------------------------------------------------------------------
# RC (.envrc / .env)
# ---------------------------------------------------------------------------

ALLOWED = "Allowed"
NOT_ALLOWED = "NotAllowed"
DENIED = "Denied"
ALLOW_STATUS_NUMBER = {ALLOWED: 0, NOT_ALLOWED: 1, DENIED: 2}

NOT_ALLOWED_MESSAGE = "%s is blocked. Run `direnv allow` to approve its content"


class RC:
    def __init__(self, path: str, allow_path: str, deny_path: str, times: FileTimes, config: Config):
        self.path = path
        self.allow_path = allow_path
        self.deny_path = deny_path
        self.times = times
        self.config = config

    @classmethod
    def from_path(cls, path: str, config: Config) -> "RC":
        file_hash(path)  # validate that the file exists and is readable
        allow_path = os.path.join(config.allow_dir(), file_hash(path))
        deny_path = os.path.join(config.deny_dir(), path_hash(path))
        times = FileTimes()
        times.update(path)
        times.update(allow_path)
        times.update(deny_path)
        return cls(path, allow_path, deny_path, times, config)

    @classmethod
    def from_env(cls, path: str, marshalled_times: str, config: Config) -> "RC":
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
        self.times.update(self.allow_path)
        if os.path.exists(self.deny_path):
            os.remove(self.deny_path)

    def deny(self) -> None:
        os.makedirs(os.path.dirname(self.deny_path), mode=0o755, exist_ok=True)
        with open(self.deny_path, "w", encoding="utf-8") as fh:
            fh.write(self.path + "\n")
        if os.path.exists(self.allow_path):
            os.remove(self.allow_path)

    def allowed(self) -> str:
        if os.path.exists(self.deny_path):
            return DENIED
        if os.path.exists(self.allow_path):
            return ALLOWED

        path = os.path.abspath(self.path)
        if self.config.whitelist_exact.get(path):
            return ALLOWED
        for prefix in self.config.whitelist_prefix:
            if path.startswith(prefix):
                return ALLOWED
        return NOT_ALLOWED

    def touch(self) -> None:
        touch(self.path)

    def load(self, previous_env: dict[str, str]):
        """Load the RC and return (environment, error).

        Like direnv, if execution fails the partial environment is returned
        with the context already recorded, so the caller can emit a diff and
        avoid retrying on every prompt.
        """
        config = self.config
        new_env = dict(previous_env)
        new_env[DIRENV_WATCHES] = self.times.marshal()
        err: Exception | None = None
        stdlib_path: str | None = None
        stdlib_is_temp = False

        try:
            status = self.allowed()
            if status == NOT_ALLOWED:
                err = DirenvError(NOT_ALLOWED_MESSAGE % self.path)
                return new_env, err
            if status == DENIED:
                return new_env, None

            import json
            import subprocess

            fn = "dotenv" if os.path.basename(self.path) == ".env" else "source_env"
            prelude = "set -euo pipefail && " if config.strict_env else ""
            rc_path = self.path.replace("\\", "/")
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
                    if isinstance(parsed, dict) and all(isinstance(v, str) for v in parsed.values()):
                        new_env = parsed
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    err = exc
            elif return_code != 0:
                err = DirenvError(f"failed to load {self.path} (exit code {return_code})")

            return new_env, err
        finally:
            if stdlib_path is not None and stdlib_is_temp:
                try:
                    os.unlink(stdlib_path)
                except OSError:
                    pass
            # Record the context even if loading was denied or failed.
            new_env[DIRENV_DIR] = "-" + os.path.dirname(self.path)
            new_env[DIRENV_FILE] = self.path
            new_env[DIRENV_DIFF] = build_env_diff(previous_env, new_env).serialize()


def find_rc(wd: str, config: Config) -> RC | None:
    rc_path = find_env_up(wd, config.load_dotenv)
    if not rc_path:
        return None
    return RC.from_path(rc_path, config)


# ---------------------------------------------------------------------------
# Shells
# ---------------------------------------------------------------------------


class Shell:
    name = "shell"
    hook_only = False

    def hook(self) -> str:
        raise DirenvError("this feature is not supported")

    def export(self, export: dict[str, str | None]) -> str:
        raise NotImplementedError

    def dump(self, env: dict[str, str]) -> str:
        raise NotImplementedError


class BashShell(Shell):
    name = "bash"

    def hook(self) -> str:
        return """_direnv_hook() {
  local previous_exit_status=$?;
  local previous_sigint_trap="$(trap -p SIGINT)";
  vars="$({{.BashSelfPath}} export bash)";
  trap -- '' SIGINT;
  eval "$vars";
  eval "${previous_sigint_trap:-trap - SIGINT}";
  return $previous_exit_status;
};
if [[ ${BLE_VERSION-} ]] && (( _ble_version >= 400 )); then
  blehook PRECMD!="_direnv_hook"
elif [[ ";${PROMPT_COMMAND[*]:-};" != *";_direnv_hook;"* ]]; then
  if [[ "$(declare -p PROMPT_COMMAND 2>&1)" == "declare -a"* ]]; then
    PROMPT_COMMAND=(_direnv_hook "${PROMPT_COMMAND[@]}")
  else
    PROMPT_COMMAND="_direnv_hook${PROMPT_COMMAND:+;$PROMPT_COMMAND}"
  fi
fi
"""

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if value is None:
                out.append(f"unset {bash_escape(key)};")
            else:
                out.append(f"export {bash_escape(key)}={bash_escape(value)};")
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        return "".join(f"export {bash_escape(k)}={bash_escape(v)};" for k, v in env.items())


class ZshShell(BashShell):
    name = "zsh"

    def hook(self) -> str:
        return """_direnv_hook() {
  setopt localoptions localtraps
  if [[ ! -o interactive || $ZSH_SUBSHELL -ne 0 ]]; then
    return
  fi
  local vars="$({{.BashSelfPath}} export zsh)"
  trap -- '' SIGINT
  eval "$vars"
  trap - SIGINT
}
typeset -ag precmd_functions
if (( ! ${precmd_functions[(I)_direnv_hook]} )); then
  precmd_functions=(_direnv_hook $precmd_functions)
fi
typeset -ag chpwd_functions
if (( ! ${chpwd_functions[(I)_direnv_hook]} )); then
  chpwd_functions=(_direnv_hook $chpwd_functions)
fi
"""


class JsonShell(Shell):
    name = "json"

    def export(self, export: dict[str, str | None]) -> str:
        import json

        return json.dumps(export, indent=2, sort_keys=True)

    def dump(self, env: dict[str, str]) -> str:
        import json

        return json.dumps(env, indent=2, sort_keys=True)


class GzEnvShell(Shell):
    name = "gzenv"

    def export(self, export: dict[str, str | None]) -> str:
        return gzenv_marshal(export)

    def dump(self, env: dict[str, str]) -> str:
        return gzenv_marshal(env)


class ElvishShell(Shell):
    name = "elvish"

    def hook(self) -> str:
        return """## hook for direnv
set @edit:before-readline = $@edit:before-readline {
\ttry {
\t\tvar m = [("{{.SelfPath}}" export elvish | from-json)]
\t\tif (> (count $m) 0) {
\t\t\tset m = (all $m)
\t\t\tkeys $m | each { |k|
\t\t\t\tif $m[$k] {
\t\t\t\t\tset-env $k $m[$k]
\t\t\t\t} else {
\t\t\t\t\tunset-env $k
\t\t\t\t}
\t\t\t}
\t\t}
\t} catch e {
\t\techo $e
\t}
}
"""

    def export(self, export: dict[str, str | None]) -> str:
        import json

        return json.dumps(export, separators=(",", ":")) + "\n"

    def dump(self, env: dict[str, str]) -> str:
        import json

        return json.dumps(env, separators=(",", ":")) + "\n"


class FishShell(Shell):
    name = "fish"

    def hook(self) -> str:
        return """
    function __direnv_export_eval --on-event fish_prompt;
        "{{.SelfPath}}" export fish | source;
        __direnv_update_fish_complete_path;

        if test "$direnv_fish_mode" != "disable_arrow";
            function __direnv_cd_hook --on-variable PWD;
                if test "$direnv_fish_mode" = "eval_after_arrow";
                    set -g __direnv_export_again 0;
                else;
                    "{{.SelfPath}}" export fish | source;
                    __direnv_update_fish_complete_path;
                end;
            end;
        end;
    end;

    function __direnv_export_eval_2 --on-event fish_preexec;
        if set -q __direnv_export_again;
            set -e __direnv_export_again;
            "{{.SelfPath}}" export fish | source;
            __direnv_update_fish_complete_path;
            echo;
        end;

        functions --erase __direnv_cd_hook;
    end;

    function __direnv_update_fish_complete_path;
        set -l desired;
        for p in $fish_complete_path;
            contains -- $p $__direnv_fish_complete_paths;
            or set -a desired $p;
        end;

        set -l added;
        for dir in (string split ':' -- $XDG_DATA_DIRS);
            test -n "$dir"; or continue;
            # same normalisation as fish's share/config.fish, so contains matches its own entries
            set -l completions_dir (string replace -r '([^/])/$' '$1' -- $dir)/fish/vendor_completions.d;
            if test -d "$completions_dir"; and not contains -- $completions_dir $desired;
                set -a desired $completions_dir;
                set -a added $completions_dir;
            end;
        end;
        set -g __direnv_fish_complete_paths $added;

        # every assignment makes fish unload autoloaded completions (complete_invalidate_path)
        if test (count $desired) -ne (count $fish_complete_path); or test "$desired" != "$fish_complete_path";
            set -g fish_complete_path $desired;
        end;
    end;
"""

    @staticmethod
    def escape(value: str) -> str:
        raw = value.encode("utf-8", "surrogateescape")
        out = ["'"]
        for char in raw:
            if char == TAB:
                out.append("'\\t'")
            elif char == LF:
                out.append("'\\n'")
            elif char == CR:
                out.append("'\\r'")
            elif char <= US:
                out.append("'\\X%02x'" % char)
            elif char in (SINGLE_QUOTE, BACKSLASH):
                out.append("\\" + chr(char))
            elif char <= TILDE:
                out.append(chr(char))
            else:
                out.append("'\\X%02x'" % char)
        out.append("'")
        return "".join(out)

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if value is None:
                out.append(f"set -e -g {self.escape(key)};")
            elif key == "PATH":
                paths = " ".join(self.escape(part) for part in value.split(":"))
                out.append(f"set -x -g PATH {paths};")
            else:
                out.append(f"set -x -g {self.escape(key)} {self.escape(value)};")
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        return self.export({k: v for k, v in env.items()})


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


class PwshShell(Shell):
    """PowerShell 7.2+ support (upstream internal/cmd/shell_pwsh.go).

    Values are PowerShell verbatim strings, so only a single quote needs
    doubling. Keys are wrapped in ``${env:...}``; the characters PowerShell
    does not allow in such names (``* ? : = [ ]``) become ``\\xHH``, and the
    braces are backtick-escaped. Unsets use ``Remove-Item -LiteralPath`` so
    the key is never interpreted as a wildcard.
    """

    name = "pwsh"

    @staticmethod
    def _escape_verbatim(value: str) -> str:
        return value.replace("'", "''")

    @staticmethod
    def _escape_env_key(key: str) -> str:
        if not key:
            return "__DiReNv_UnReAcHaBlE__"
        out = []
        for char in key:
            if char in "*:=?[]":
                out.append(f"\\x{ord(char):02x}")
            elif char == "{":
                out.append("`{")
            elif char == "}":
                out.append("`}")
            else:
                out.append(char)
        return "".join(out)

    @staticmethod
    def _escape_verbatim_env_key(key: str) -> str:
        if not key:
            return "__DiReNv_UnReAcHaBlE__"
        return key.replace("'", "''")

    def hook(self) -> str:
        return """using namespace System;
using namespace System.Management.Automation;

if ($PSVersionTable.PSVersion.Major -lt 7 -or ($PSVersionTable.PSVersion.Major -eq 7 -and $PSVersionTable.PSVersion.Minor -lt 2)) {
    throw "direnv: PowerShell version $($PSVersionTable.PSVersion) does not meet the minimum required version 7.2!"
}

$hook = [EventHandler[LocationChangedEventArgs]] {
  param([object] $source, [LocationChangedEventArgs] $eventArgs)
  end {
    $export = (& '{{.PwshSelfPath}}' export pwsh) -join [Environment]::NewLine;
    if ($export) {
      Invoke-Expression -Command $export;
    }
  }
};
$currentAction = $ExecutionContext.SessionState.InvokeCommand.LocationChangedAction;
if ($currentAction) {
  $ExecutionContext.SessionState.InvokeCommand.LocationChangedAction = [Delegate]::Combine($currentAction, $hook);
}
else {
  $ExecutionContext.SessionState.InvokeCommand.LocationChangedAction = $hook;
};
"""

    def export(self, export: dict[str, str | None]) -> str:
        unsets = []
        exports = []
        for key, value in export.items():
            if not key:
                continue
            if value is None:
                unsets.append(self._unset(key))
            else:
                exports.append(self._export(key, value))
        return "".join(unsets) + "".join(exports)

    def dump(self, env: dict[str, str]) -> str:
        return "".join(self._export(key, value) for key, value in env.items())

    def _export(self, key: str, value: str) -> str:
        key = self._escape_env_key(key)
        value = self._escape_verbatim(value)
        return f"${{env:{key}}}='{value}';"

    def _unset(self, key: str) -> str:
        key = self._escape_verbatim_env_key(key)
        return f"Remove-Item -LiteralPath 'env:/{key}';"


class GhaShell(Shell):
    """GitHub Actions ``$GITHUB_ENV`` support (upstream shell_gha.go).

    Each value is written as a heredoc-style ``KEY<<DELIMITER`` block with a
    random delimiter, so multi-line values reach the Actions runner intact.
    Removals are a no-op: the runner overwrites the environment file.
    """

    name = "gha"

    @staticmethod
    def _valid_key(key: str) -> bool:
        """Go's ``^[A-Za-z_][A-Za-z0-9_]*$`` without importing ``re``."""
        if not key:
            return False
        first = key[0]
        if first != "_" and not ("A" <= first <= "Z") and not ("a" <= first <= "z"):
            return False
        for char in key[1:]:
            if (
                char != "_"
                and not ("0" <= char <= "9")
                and not ("A" <= char <= "Z")
                and not ("a" <= char <= "z")
            ):
                return False
        return True

    def hook(self) -> str:
        raise DirenvError("Hook not implemented for GitHub Actions shell")

    @staticmethod
    def _generate_delimiter() -> str:
        return "ghadelimiter_" + os.urandom(16).hex()

    def _export(self, key: str, value: str) -> str:
        delimiter = self._generate_delimiter()
        if delimiter in key or delimiter in value:
            sys.stderr.write(
                f"direnv: Delimiter collision detected for key {key}, "
                "regenerating delimiter\n"
            )
            delimiter = self._generate_delimiter()
            if delimiter in key or delimiter in value:
                raise DirenvError(
                    f"delimiter collision after regeneration for key {key}"
                )
        return f"{key}<<{delimiter}\n{value}\n{delimiter}\n"

    def _check_key(self, key: str) -> bool:
        if self._valid_key(key):
            return True
        sys.stderr.write(f"direnv: Skipping invalid environment variable key: {key}\n")
        return False

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if not self._check_key(key):
                continue
            if value is None:
                continue
            out.append(self._export(key, value))
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        out = []
        for key, value in env.items():
            if not self._check_key(key):
                continue
            out.append(self._export(key, value))
        return "".join(out)


class VimShell(Shell):
    """Vim support for the direnv.vim plugin (upstream shell_vim.go).

    The output is Vim script: ``call setenv(...)`` per variable and
    ``v:null`` for removals. There is no hook; use the plugin instead.

    This branch carries the fix for direnv/direnv#1676 (local #23) ahead of
    upstream: Vim script single-quoted strings do not interpret escapes, so
    values are emitted as double-quoted strings instead — a backslash
    becomes ``\\\\``, a double quote ``\\"``, and a newline ``\\n``, which
    is a NUL in the Vim string that ``setenv()`` exports as a real LF.
    """

    name = "vim"

    def hook(self) -> str:
        raise DirenvError(
            "this feature is not supported. Install the direnv.vim plugin instead"
        )

    @staticmethod
    def _escape(value: str) -> str:
        value = (
            value.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\n", "\\n")
        )
        return '"' + value + '"'

    def _export(self, key: str, value: str) -> str:
        return f"call setenv({self._escape(key)},{self._escape(value)})\n"

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if value is None:
                out.append(f"call setenv({self._escape(key)},v:null)\n")
            else:
                out.append(self._export(key, value))
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        return "".join(self._export(key, value) for key, value in env.items())


class MurexShell(Shell):
    """Murex shell support (upstream shell_murex.go).

    Both `export` and `dump` emit a single JSON document; the hook (installed
    with `direnv hook murex`) parses it with `formap` and applies it with
    `export`. The output matches Go's encoding/json, which upstream uses:
    compact, sorted keys, literal UTF-8, HTML-escaped ``<``, ``>`` and ``&``,
    plus a trailing newline.
    """

    name = "murex"

    def hook(self) -> str:
        return """event: onPrompt direnv_hook=before {
	"{{.SelfPath}}" export murex -> set exports
	if { $exports != "" } {
		$exports -> :json: formap key value {
			if { is-null value } then {
				!export "$key"
			} else {
				$value -> export "$key"
			}
		}
	}
}"""

    @staticmethod
    def _json_document(items: dict[str, str | None]) -> str:
        import json

        body = json.dumps(
            dict(sorted(items.items())),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        for char, escape in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026")):
            body = body.replace(char, escape)
        return body + "\n"

    def export(self, export: dict[str, str | None]) -> str:
        return self._json_document(export)

    def dump(self, env: dict[str, str]) -> str:
        return self._json_document(env)


class SystemdShell(Shell):
    """systemd EnvironmentFile support (upstream shell_systemd.go).

    Not a shell: the output is a systemd ``EnvironmentFile`` and there is no
    hook. Removals are skipped because the format cannot unset variables.
    Values keep upstream's sanitizer: if the value contains a newline, a
    backslash or a quote it is re-quoted, and this branch carries the fix
    for direnv/direnv#1677 (local #24): a value that looks already wrapped
    in single quotes is emitted in full inside double quotes instead of the
    ``\\'`` escapes the parser does not honor.
    """

    name = "systemd"

    def hook(self) -> str:
        raise DirenvError("this feature is not supported")

    @staticmethod
    def _cut_encapsulated(value: str, quote: str) -> tuple[str, bool]:
        if value.startswith(quote):
            inner = value[len(quote):]
            if inner.endswith(quote):
                return inner[:-len(quote)], True
        return value, False

    @classmethod
    def _sanitize(cls, value: str) -> str:
        if not any(char in value for char in "\n\\\"'"):
            return value
        # This branch carries the fix for direnv/direnv#1677 (local #24)
        # ahead of upstream: the EnvironmentFile parser does not honor
        # escapes inside single quotes (neither \' nor doubled ''), so a
        # value that looks already wrapped in single quotes is emitted in
        # full inside double quotes, where \" is honored and the value's own
        # enclosing quotes stay part of it.
        _, encapsulated = cls._cut_encapsulated(value, "'")
        if encapsulated:
            return '"' + value.replace('"', '\\"') + '"'
        inner, _ = cls._cut_encapsulated(value, '"')
        return '"' + inner.replace('"', '\\"') + '"'

    def _export(self, key: str, value: str) -> str:
        return f"{key}={self._sanitize(value)}\n"

    def export(self, export: dict[str, str | None]) -> str:
        return "".join(
            self._export(key, value)
            for key, value in export.items()
            if value is not None
        )

    def dump(self, env: dict[str, str]) -> str:
        return "".join(self._export(key, value) for key, value in env.items())


class XonshShell(Shell):
    """xonsh support: the hook applies `export json` through XSH.env."""

    name = "xonsh"
    hook_only = True

    def hook(self) -> str:
        return '''# direnv xonsh hook (generated by `direnv hook xonsh`)
import json
import subprocess

from xonsh.events import events

_DIRENV_EXE = {{.PySelfPath}}


def _direnv_update():
    from xonsh.built_ins import XSH

    r = subprocess.run(
        [_DIRENV_EXE, "export", "json"],
        capture_output=True,
        text=True,
        env=XSH.env.detype(),
    )
    if r.stderr.strip():
        print(r.stderr, end="")
    if r.returncode == 0 and r.stdout.strip():
        for key, value in json.loads(r.stdout).items():
            if value is None:
                XSH.env.pop(key, None)
            else:
                XSH.env[key] = value


@events.on_chdir
def _direnv_on_chdir(olddir, newdir, **kw):
    _direnv_update()


_direnv_update()
'''

    def export(self, export: dict[str, str | None]) -> str:
        raise DirenvError(
            "the xonsh target does not have an export format; use 'export json'"
        )

    def dump(self, env: dict[str, str]) -> str:
        raise DirenvError(
            "the xonsh target does not have a dump format; use 'dump json'"
        )


BASH = BashShell()
ZSH = ZshShell()
JSON_SHELL = JsonShell()
GZENV = GzEnvShell()
ELVISH = ElvishShell()
FISH = FishShell()
TCSH = TcshShell()
PWSH = PwshShell()
GHA = GhaShell()
VIM = VimShell()
MUREX = MurexShell()
SYSTEMD = SystemdShell()
XONSH = XonshShell()

SUPPORTED_SHELLS: dict[str, Shell] = {
    "bash": BASH,
    "elvish": ELVISH,
    "fish": FISH,
    "gha": GHA,
    "gzenv": GZENV,
    "json": JSON_SHELL,
    "murex": MUREX,
    "pwsh": PWSH,
    "systemd": SYSTEMD,
    "tcsh": TCSH,
    "vim": VIM,
    "xonsh": XONSH,
    "zsh": ZSH,
}

def detect_shell(target: str) -> Shell | None:
    target = os.path.basename(target)
    if target.startswith("-"):
        target = target[1:]
    return SUPPORTED_SHELLS.get(target)


def supported_shell_list() -> str:
    return "[" + ", ".join(
        sorted(name for name, shell in SUPPORTED_SHELLS.items() if not shell.hook_only)
    ) + "]"


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_export(env: dict[str, str], args: list[str], config: Config) -> None:
    log_debug("export: start")
    if env_is_true(env, DIRENV_DISABLE):
        log_debug("direnv is disabled by environment variable")
        return

    target = args[1] if len(args) > 1 else ""
    shell = detect_shell(target)
    if shell is None:
        raise DirenvError(f"unknown target shell '{target}'")

    loaded_rc = config.loaded_rc()
    to_load = find_env_up(config.work_dir, config.load_dotenv)

    if loaded_rc is None and not to_load and not env.get(DIRENV_DIFF):
        return

    if not to_load:
        log_debug("no RC found, unloading")
    elif loaded_rc is None:
        log_debug("no RC (implies no DIRENV_DIFF), loading")
    elif loaded_rc.path != to_load:
        log_debug("new RC, loading")
    else:
        try:
            loaded_rc.times.check()
        except CheckFailed:
            log_debug("file changed, reloading")
        else:
            if env.get(DIRENV_REQUIRED):
                log_debug("required files pending, reloading")
            else:
                log_debug("no update needed")
                return

    previous_env = config.revert(env)
    err: Exception | None = None
    new_env: dict[str, str] | None

    if not to_load:
        if diff_status(build_env_diff(env, previous_env)):
            log_status(config, "unloading")
        new_env = dict(previous_env)
        clean_context(new_env)
    else:
        try:
            new_env, err = config.env_from_rc(to_load, previous_env)
        except DirenvError as exc:
            log_debug(f"err: {exc}")
            raise
        if err is not None:
            log_debug(f"err: {err}")
        if new_env is None:
            if err is not None:
                raise err
            return

    out = diff_status(build_env_diff(previous_env, new_env))
    if out and not config.hide_env_diff:
        log_status(config, "export " + out)

    sys.stdout.write(build_env_diff(env, new_env).to_shell(shell))
    sys.stdout.flush()

    if err is not None:
        raise err


def diff_status(diff: EnvDiff) -> str:
    if not diff.any():
        return ""
    out = []
    for key in diff.prev:
        if key not in diff.next and not key.startswith("DIRENV_"):
            out.append("-" + key)
    for key in diff.next:
        if key.startswith("DIRENV_"):
            continue
        if key in diff.prev:
            out.append("~" + key)
        else:
            out.append("+" + key)
    out.sort()
    return " ".join(out)


def _rc_arg_path(args: list[str]) -> str:
    if len(args) > 1:
        rc_path = os.path.abspath(args[1])
        if not os.path.exists(rc_path):
            raise DirenvError(f"{args[1]} does not exist")
        rc_path = os.path.realpath(rc_path)
        return rc_path
    return os.getcwd()


def cmd_allow(env: dict[str, str], args: list[str], config: Config) -> None:
    rc_path = _rc_arg_path(args)

    if not os.path.exists(config.allow_dir()):
        old_allow_dir = os.path.join(config.conf_dir, "allow")
        if os.path.exists(old_allow_dir):
            print(
                "\nMigrating the allow data to the new location\n\n"
                "The allowed .envrc or .env permissions used to be stored in the XDG_CONFIG_HOME. It's\n"
                "better to keep that folder for user-editable configuration so the data is\n"
                "being moved to XDG_DATA_HOME.\n"
            )
            print(f"moving {old_allow_dir} to {config.allow_dir()}")
            os.makedirs(os.path.dirname(config.allow_dir()), mode=0o755, exist_ok=True)
            os.rename(old_allow_dir, config.allow_dir())
            print(f"creating a symlink back from {config.allow_dir()} to {old_allow_dir} for back-compat.")
            os.symlink(config.allow_dir(), old_allow_dir)
            print("")
            print("All done, have a nice day!")

    rc = find_rc(rc_path, config)
    if rc is None:
        if config.load_dotenv:
            raise DirenvError(".envrc or .env file not found")
        raise DirenvError(".envrc file not found")

    rc.allow()

    required = env.get(DIRENV_REQUIRED, "")
    if required:
        allow_required_files(rc.path, required, config)


def allow_required_files(rc_path: str, required_paths: str, config: Config) -> None:
    rc_dir = os.path.dirname(rc_path)
    envrc_hash = path_hash(rc_path)
    allowed_dir = os.path.join(config.allowed_required_dir(), envrc_hash)
    os.makedirs(allowed_dir, mode=0o755, exist_ok=True)

    for rel_path in required_paths.split(":"):
        if not rel_path:
            continue
        abs_path = os.path.join(rc_dir, rel_path)
        try:
            digest = file_hash(abs_path)
        except FileNotFoundError as exc:
            raise DirenvError(f"required file does not exist: {rel_path}") from exc
        except OSError as exc:
            raise DirenvError(f"failed to hash required file {rel_path}: {exc}") from exc
        with open(os.path.join(allowed_dir, digest), "w", encoding="utf-8") as fh:
            fh.write(rel_path + "\n")
        print(f"direnv: allowing {rel_path}")


def cmd_deny(env: dict[str, str], args: list[str], config: Config) -> None:
    rc_path = _rc_arg_path(args)
    rc = find_rc(rc_path, config)
    if rc is None:
        if config.load_dotenv:
            raise DirenvError(".envrc or .env file not found")
        raise DirenvError(".envrc file not found")

    allowed_dir = os.path.join(config.allowed_required_dir(), path_hash(rc.path))
    if os.path.exists(allowed_dir):
        import shutil

        shutil.rmtree(allowed_dir)
    rc.deny()


def cmd_check_required(env: dict[str, str], args: list[str], config: Config) -> None:
    if len(args) < 2:
        raise DirenvError("a shell name is required")
    if len(args) < 3:
        raise DirenvError("an envrc path is required")
    if len(args) < 4:
        raise DirenvError("at least one file path is required")

    shell = detect_shell(args[1])
    if shell is None:
        raise DirenvError(f"unknown target shell '{args[1]}'")

    envrc_path = os.path.abspath(args[2])
    envrc_dir = os.path.dirname(envrc_path)
    allowed_dir = os.path.join(config.allowed_required_dir(), path_hash(envrc_path))

    missing: list[str] = []
    for rel_path in args[3:]:
        if os.path.isabs(rel_path):
            message = "require_allowed: path must be relative: " + rel_path
            print(f"log_error {bash_escape(message)};")
            print("exit 1;")
            return
        if ".." in rel_path:
            message = "require_allowed: path must not contain '..': " + rel_path
            print(f"log_error {bash_escape(message)};")
            print("exit 1;")
            return

        abs_path = os.path.join(envrc_dir, rel_path)
        try:
            digest = file_hash(abs_path)
        except OSError:
            missing.append(rel_path)
            continue
        if not os.path.exists(os.path.join(allowed_dir, digest)):
            missing.append(rel_path)

    if missing:
        sys.stdout.write(shell.export({DIRENV_REQUIRED: ":".join(missing)}))
        if len(missing) == 1:
            file_list = missing[0] + " requires"
        else:
            file_list = " and ".join(missing) + " require"
        message = file_list + " approval. Run 'direnv allow' to approve."
        print(f"log_error {bash_escape(message)};")
        print("exit 0;")


def cmd_watch(env: dict[str, str], args: list[str]) -> None:
    if len(args) < 2:
        raise DirenvError("a path is required to add to the list of watches")
    shell_name = args[1] if len(args) >= 2 else "bash"
    shell = detect_shell(shell_name)
    if shell is None:
        raise DirenvError(f"unknown target shell '{shell_name}'")

    watches = FileTimes()
    watch_string = env.get(DIRENV_WATCHES)
    if watch_string:
        watches = FileTimes.unmarshal(watch_string)

    for path in args[2:]:
        watches.update(path)

    sys.stdout.write(shell.export({DIRENV_WATCHES: watches.marshal()}))


def cmd_watch_dir(env: dict[str, str], args: list[str]) -> None:
    if len(args) < 3:
        raise DirenvError("a directory is required to add to the list of watches")
    shell = detect_shell(args[1])
    if shell is None:
        raise DirenvError(f"unknown target shell '{args[1]}'")
    directory = args[2]
    if not os.path.exists(directory):
        raise DirenvError(f"dir '{directory}' does not exist")

    watches = FileTimes()
    watch_string = env.get(DIRENV_WATCHES)
    if watch_string:
        watches = FileTimes.unmarshal(watch_string)

    def walk(path: str) -> None:
        st = os.lstat(path)
        watches.new_time(path, int(st.st_mtime), True)
        if stat.S_ISDIR(st.st_mode):
            try:
                entries = sorted(os.listdir(path))
            except OSError:
                return
            for name in entries:
                walk(os.path.join(path, name))

    try:
        walk(directory)
    except OSError as exc:
        raise DirenvError(f"failed to recursively watch dir '{directory}': {exc}") from exc

    sys.stdout.write(shell.export({DIRENV_WATCHES: watches.marshal()}))


def cmd_watch_list(env: dict[str, str], args: list[str]) -> None:
    shell_name = args[1] if len(args) >= 2 else "bash"
    shell = detect_shell(shell_name)
    if shell is None:
        raise DirenvError(f"unknown target shell '{shell_name}'")

    watches = FileTimes()
    watch_string = env.get(DIRENV_WATCHES)
    if watch_string:
        watches = FileTimes.unmarshal(watch_string)

    for index, line in enumerate(sys.stdin, start=1):
        line = line.rstrip("\n")
        if not line:
            continue
        parts = line.split(" ", 1)
        if len(parts) != 2:
            raise DirenvError(f"line {index}: expected to contain two elements")
        try:
            mtime = int(parts[0])
        except ValueError as exc:
            raise DirenvError(f"line {index}: {exc}") from exc
        watches.new_time(parts[1], mtime, True)

    sys.stdout.write(shell.export({DIRENV_WATCHES: watches.marshal()}))


def cmd_watch_print(env: dict[str, str], args: list[str]) -> None:
    watches = FileTimes()
    watch_string = env.get(DIRENV_WATCHES)
    separator = "\0" if len(args) > 1 and args[1] == "--null" else "\n"
    if watch_string:
        watches = FileTimes.unmarshal(watch_string)
    for item in watches.list:
        sys.stdout.write(item.path + separator)


def cmd_current(env: dict[str, str], args: list[str]) -> None:
    if len(args) < 2:
        raise DirenvError("missing PATH argument")
    watches = FileTimes()
    watch_string = env.get(DIRENV_WATCHES)
    if watch_string:
        watches = FileTimes.unmarshal(watch_string)
    watches.check_one(args[1])


def cmd_dump(env: dict[str, str], args: list[str]) -> None:
    target = args[1] if len(args) > 1 else "gzenv"
    if len(args) > 2:
        file_path = args[2]
    else:
        file_path = os.environ.get(DIRENV_DUMP_FILE_PATH, "")

    writer = sys.stdout
    close_writer = False
    if file_path:
        if file_path.isdigit():
            writer = os.fdopen(int(file_path), "w", encoding="utf-8", closefd=False)
        else:
            writer = open(file_path, "w", encoding="utf-8")
            close_writer = True

    try:
        shell = detect_shell(target)
        if shell is None:
            raise DirenvError(f"unknown target shell '{target}'")
        writer.write(shell.dump(env) + "\n")
        writer.flush()
    finally:
        if close_writer:
            writer.close()


def cmd_apply_dump(env: dict[str, str], args: list[str]) -> None:
    if len(args) < 2:
        raise DirenvError("not enough arguments")
    if len(args) > 2:
        raise DirenvError("too many arguments")
    with open(args[1], "r", encoding="utf-8") as fh:
        dumped = fh.read()
    dumped_env = gzenv_unmarshal(dumped)
    if not isinstance(dumped_env, dict):
        raise DirenvError("invalid dump")
    diff = build_env_diff(env, {str(k): str(v) for k, v in dumped_env.items()})
    print(diff.to_shell(BASH))


def cmd_show_dump(env: dict[str, str], args: list[str]) -> None:
    import json

    if len(args) < 2:
        raise DirenvError("missing DUMP argument")
    obj = gzenv_unmarshal(args[1])
    print(json.dumps(obj, indent=2, sort_keys=True))


def cmd_dotenv(env: dict[str, str], args: list[str]) -> None:
    if len(args) > 1:
        shell = detect_shell(args[1])
        if shell is None:
            raise DirenvError(f"unknown target shell '{args[1]}'")
    else:
        shell = BASH

    target = args[2] if len(args) > 2 else ""
    if not target:
        target = ".env"

    with open(target, "rb") as fh:
        data = fh.read()

    absolute = os.path.abspath(target)
    os.environ["PWD"] = os.path.dirname(absolute)

    parsed = dotenv_parse(data.decode("utf-8", "surrogateescape"))
    print(shell.export(parsed))


def cmd_exec(env: dict[str, str], args: list[str], config: Config) -> None:
    if len(args) < 2:
        raise DirenvError("missing DIR and COMMAND arguments")

    rc_path = os.path.normpath(args[1])
    try:
        st = os.stat(rc_path)
    except OSError as exc:
        raise DirenvError(str(exc)) from exc

    if stat.S_ISDIR(st.st_mode):
        if len(args) < 3:
            raise DirenvError("missing COMMAND argument")
        command = args[2]
        command_args = args[2:]
    else:
        command = rc_path
        rc_path = os.path.dirname(rc_path)
        command_args = args[1:]

    previous_env = config.revert(env)
    clean_context(previous_env)

    to_load = find_env_up(rc_path, config.load_dotenv)
    if to_load:
        new_env, err = config.env_from_rc(to_load, previous_env)
        if err is not None:
            raise err
    else:
        new_env = previous_env

    command_path = look_path(command, new_env.get("PATH", ""))
    if command_path is None:
        raise DirenvError(f"command '{command}' not found on PATH '{new_env.get('PATH', '')}'")

    os.execve(command_path, command_args, to_go_env(new_env))


def cmd_hook(env: dict[str, str], args: list[str], config: Config) -> None:
    import json

    target = args[1] if len(args) > 1 else ""
    shell = detect_shell(target)
    if shell is None:
        raise DirenvError(f"unknown target shell '{target}'")
    hook = shell.hook()
    hook = hook.replace("{{.BashSelfPath}}", bash_escape(config.self_path))
    hook = hook.replace("{{.PwshSelfPath}}", config.self_path.replace("'", "''"))
    hook = hook.replace("{{.PySelfPath}}", json.dumps(config.self_path))
    hook = hook.replace("{{.SelfPath}}", config.self_path)
    sys.stdout.write(hook)


def cmd_stdlib(env: dict[str, str], args: list[str], config: Config) -> None:
    text = stdlib_text().replace('"$(command -v direnv)"', bash_escape(config.self_path), 1)
    print(text)


def cmd_status(env: dict[str, str], args: list[str], config: Config) -> None:
    import json

    if len(args) > 1 and args[1] in ("-json", "--json"):
        loaded = config.loaded_rc()
        found = config.find_rc()
        output = {
            "config": {"SelfPath": config.self_path, "ConfigDir": config.conf_dir},
            "state": {
                "loadedRC": None
                if loaded is None
                else {"path": loaded.path, "allowed": ALLOW_STATUS_NUMBER[loaded.allowed()]},
                "foundRC": None
                if found is None
                else {"path": found.path, "allowed": ALLOW_STATUS_NUMBER[found.allowed()]},
            },
        }
        print(json.dumps(output, indent=2, sort_keys=True))
        return

    print("direnv exec path", config.self_path)
    print("DIRENV_CONFIG", config.conf_dir)
    print("bash_path", config.bash_path)
    print("disable_stdin", config.disable_stdin)
    print("warn_timeout", config.warn_timeout)
    print("whitelist.prefix", config.whitelist_prefix)
    print("whitelist.exact", config.whitelist_exact)

    loaded = config.loaded_rc()
    found = config.find_rc()
    if loaded is not None:
        format_rc("Loaded", loaded)
    else:
        print("No .envrc or .env loaded")
    if found is not None:
        format_rc("Found", found)
    else:
        print("No .envrc or .env found")


def format_rc(desc: str, rc: RC) -> None:
    work_dir = os.path.dirname(rc.path)
    print(desc, "RC path", rc.path)
    for item in rc.times.list:
        print(desc, "watch:", item.formatted(work_dir))
    print(desc, "RC allowed", ALLOW_STATUS_NUMBER[rc.allowed()])
    print(desc, "RC allowPath", rc.allow_path)


def cmd_reload(env: dict[str, str], args: list[str], config: Config) -> None:
    found = config.find_rc()
    if found is None:
        raise DirenvError(".envrc not found")
    if found.allowed() == DENIED:
        raise DirenvError(NOT_ALLOWED_MESSAGE % found.path)
    found.touch()


def cmd_log(env: dict[str, str], args: list[str], config: Config) -> None:
    if len(args) != 3:
        raise DirenvError("invalid arguments")
    log_type, message = args[1], args[2]
    if log_type in ("--status", "-status"):
        log_status(config, message)
    elif log_type in ("--error", "-error"):
        log_error(config, message)
    else:
        raise DirenvError(f"invalid log-type '{log_type}'")


def cmd_version(env: dict[str, str], args: list[str]) -> None:
    if len(args) > 1:
        at_least = args[1] if args[1].startswith("v") else "v" + args[1]
        if not semver_valid(at_least):
            raise DirenvError(f"{at_least} is not a valid semver version")
        current = VERSION if VERSION.startswith("v") else "v" + VERSION
        if semver_compare(current, at_least) < 0:
            raise DirenvError(f"current version {current} is older than the desired version {at_least}")
    else:
        print(VERSION)


def semver_valid(version: str) -> bool:
    import re

    return re.match(r"^v\d+\.\d+\.\d+([-+].*)?$", version) is not None


def semver_compare(a: str, b: str) -> int:
    import re

    def parts(version: str):
        version = version[1:] if version.startswith("v") else version
        core = re.split(r"[-+]", version, 1)[0]
        return tuple(int(part) for part in core.split(".")[:3])

    pa, pb = parts(a), parts(b)
    return (pa > pb) - (pa < pb)


def cmd_fetchurl(env: dict[str, str], args: list[str], config: Config) -> None:
    if len(args) < 2:
        raise DirenvError("missing URL argument")

    url = args[1]
    integrity = ""
    if len(args) > 2:
        integrity = args[2].replace("_", "/")
        parse_sri(integrity)  # validate

    cas_dir = os.path.join(config.cache_dir, "cas")

    if integrity:
        algo, digest = parse_sri(integrity)
        cached = os.path.join(cas_dir, digest.hex())
        if file_exists(cached):
            print(cached)
            return

    # Deferred imports: these modules are expensive to import and only
    # fetchurl needs them. Startup time matters on every export (see the
    # process-fork performance note).
    import base64
    import hashlib
    import tempfile
    import urllib.request

    os.makedirs(cas_dir, mode=0o755, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix="tmp", dir=cas_dir)
    try:
        hasher = hashlib.sha256()
        with os.fdopen(fd, "wb") as tmp_file:
            try:
                with urllib.request.urlopen(url) as response:
                    if getattr(response, "status", 200) != 200:
                        raise DirenvError(f"expected status code 200 but got {response.status}")
                    while True:
                        chunk = response.read(65536)
                        if not chunk:
                            break
                        tmp_file.write(chunk)
                        hasher.update(chunk)
            except Exception as exc:  # noqa: BLE001
                raise DirenvError(str(exc)) from exc
        os.chmod(tmp_path, 0o500)
        calculated = "sha256-" + base64.b64encode(hasher.digest()).decode("ascii")
        if integrity and calculated != integrity:
            raise DirenvError(f"hash mismatch. Expected '{integrity}' but got '{calculated}'")
        cas_file = os.path.join(cas_dir, hasher.hexdigest())
        if not file_exists(cas_file):
            os.replace(tmp_path, cas_file)
            tmp_path = ""
        if not integrity:
            if sys.stdout.isatty():
                print(f"Found hash: {calculated}\n")
                print("Invoke fetchurl again with the hash as an argument to get the disk location:\n")
                print(f'  direnv fetchurl "{url}" "{calculated}"')
                print(f"  #=> {cas_file}")
            else:
                print(calculated)
        else:
            print(cas_file)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


def parse_sri(value: str):
    import base64

    if "-" not in value:
        raise DirenvError(f"sri: not a hash {value}")
    algo, encoded = value.split("-", 1)
    if algo not in ("sha256", "sha384", "sha512"):
        raise DirenvError(f"sri: unsupported algo {algo}")
    try:
        digest = base64.b64decode(encoded, validate=True)
    except Exception as exc:  # noqa: BLE001
        raise DirenvError(str(exc)) from exc
    return algo, digest


def cmd_prune(env: dict[str, str], args: list[str], config: Config) -> None:
    allowed_dir = config.allow_dir()
    valid_envrcs: dict[str, str] = {}
    try:
        names = os.listdir(allowed_dir)
    except OSError as exc:
        raise DirenvError(str(exc)) from exc

    for name in names:
        filename = os.path.join(allowed_dir, name)
        if os.path.isdir(filename):
            continue
        try:
            with open(filename, "r", encoding="utf-8") as fh:
                envrc = fh.read().strip()
        except OSError:
            continue
        if not envrc:
            continue
        if not file_exists(envrc):
            os.remove(filename)
            continue
        try:
            digest = file_hash(envrc)
        except OSError:
            os.remove(filename)
            continue
        if digest != name:
            os.remove(filename)
        else:
            valid_envrcs[path_hash(envrc)] = envrc

    required_root = config.allowed_required_dir()
    if not os.path.isdir(required_root):
        return
    for entry in os.listdir(required_root):
        subdir = os.path.join(required_root, entry)
        envrc = valid_envrcs.get(entry)
        if envrc is None:
            import shutil

            shutil.rmtree(subdir, ignore_errors=True)
            continue
        envrc_dir = os.path.dirname(envrc)
        try:
            files = os.listdir(subdir)
        except OSError:
            continue
        for digest in files:
            filename = os.path.join(subdir, digest)
            try:
                with open(filename, "r", encoding="utf-8") as fh:
                    rel_path = fh.read().strip()
            except OSError:
                continue
            abs_path = os.path.join(envrc_dir, rel_path)
            try:
                current = file_hash(abs_path)
            except OSError:
                current = ""
            if current != digest:
                os.remove(filename)


def cmd_edit(env: dict[str, str], args: list[str], config: Config) -> None:
    found = config.find_rc()
    times = found.times if found is not None else None

    if len(args) > 1:
        rc_path = args[1]
        if os.path.isdir(rc_path):
            rc_path = os.path.join(rc_path, ".envrc")
    else:
        if found is None:
            raise DirenvError(
                ".envrc or .env not found. Use `direnv edit .` to create a new .envrc in the current directory"
            )
        rc_path = found.path

    editor = env.get("EDITOR", "")
    if not editor:
        log_error(config, "$EDITOR not found.")
        editor = detect_editor(env.get("PATH", ""))
        if not editor:
            raise DirenvError("could not find a default editor in the PATH")

    run = f"{editor} {bash_escape(rc_path)}"
    import subprocess

    result = subprocess.run([config.bash_path, "-c", run], stdin=None, stdout=None, stderr=None)
    if result.returncode != 0:
        raise DirenvError(f"editor exited with status {result.returncode}")

    found = find_rc(rc_path, config)
    if found is not None and (times is None or _times_changed(times)):
        found.allow()


def _times_changed(times: FileTimes) -> bool:
    try:
        times.check()
        return False
    except (CheckFailed, OSError):
        return True


EDITORS = [["editor"], ["subl", "-w"], ["mate", "-w"], ["open", "-t", "-W"], ["nano"], ["vim"], ["emacs"]]


def detect_editor(pathenv: str) -> str:
    for editor in EDITORS:
        if look_path(editor[0], pathenv):
            return " ".join(editor)
    return ""


def look_path(file: str, pathenv: str) -> str | None:
    if "/" in file or (os.sep in file):
        return file if is_executable(file) else None
    if not pathenv:
        return None
    for directory in pathenv.split(":"):
        if directory == "":
            directory = "."
        candidate = os.path.join(directory, file)
        if is_executable(candidate):
            return candidate
    return None


def is_executable(path: str) -> bool:
    try:
        st = os.stat(path)
    except OSError:
        return False
    return not stat.S_ISDIR(st.st_mode) and bool(st.st_mode & 0o111)


def cmd_help(env: dict[str, str], args: list[str]) -> None:
    show_private = len(args) > 1
    print(f"direnv v{VERSION}")
    print("Usage: direnv COMMAND [...ARGS]")
    print("")
    print("Available commands")
    print("------------------")
    for command in COMMANDS:
        opts = (" " + " ".join(command.args)) if command.args else ""
        if command.private:
            if show_private:
                print(f"*{command.name}{opts}:")
                print(f"  {command.desc}")
        else:
            print(f"{command.name}{opts}:")
            aliases = [alias for alias in command.aliases if not alias.startswith("-")]
            if aliases:
                print(f"  aliases: {', '.join(aliases)}")
            print(f"  {command.desc}")
    if show_private:
        print("* = private commands")


# ---------------------------------------------------------------------------
# .env parser (port of pkg/dotenv)
# ---------------------------------------------------------------------------

# The pattern is compiled lazily: `re` is expensive to import and only the
# `.env` parser, semver checks and log filters need it.
_LINE_PATTERN = r"""
    \A
    \s*
    (?:
      |
      \#.*
      |
      (?:export\s+)?
      ([\w\.]+)
      (?:\s*=\s*|:\s+?)
      (
        '(?:\\.|[^'])*'
        |
        "(?:\\.|[^"])*"
        |
        [^\s\#\n]+
      )?
      \s*
      (?:\#.*)?
    )
    \Z
    """

_LINE_RE = None


def line_re():
    global _LINE_RE
    if _LINE_RE is None:
        import re

        _LINE_RE = re.compile(_LINE_PATTERN, re.VERBOSE)
    return _LINE_RE


def dotenv_parse(data: str) -> dict[str, str]:
    import re

    result: dict[str, str] = {}
    pattern = line_re()
    lines = re.split(r"[\r\n]+", data)
    in_multiline = False
    multiline_value = ""
    quote_char = ""

    for line in lines:
        if in_multiline:
            multiline_value += "\n" + line
            if line.rstrip().endswith(quote_char):
                match = pattern.match(multiline_value)
                if match and len(match.groups()) >= 2 and match.group(1) and match.group(2):
                    parse_dotenv_value(match.group(1), match.group(2), result)
                in_multiline = False
            continue

        trimmed = line.lstrip(" \t")
        if not trimmed.startswith("#") and ("=" in line or ":" in line):
            sep_index = min(
                (index for index in (line.find("="), line.find(":")) if index >= 0),
                default=-1,
            )
            if 0 < sep_index < len(line) - 1:
                after_sep = line[sep_index + 1 :]
                trimmed_after = after_sep.lstrip(" \t")
                if trimmed_after and trimmed_after[0] in "\"'":
                    if dotenv_unclosed_quote(trimmed_after):
                        quote_char = trimmed_after[0]
                        in_multiline = True
                        multiline_value = line
                        continue

        match = pattern.match(line)
        if not match:
            raise DirenvError(f"invalid line: {line}")
        if not match.group(1):
            continue
        parse_dotenv_value(match.group(1), match.group(2) or "", result)

    if in_multiline:
        raise DirenvError("unclosed quoted value in .env file")
    return result


def dotenv_unclosed_quote(value: str) -> bool:
    quote = value[0]
    i = 1
    while i < len(value):
        char = value[i]
        if char == "\\":
            if i + 1 < len(value) and value[i + 1] == quote:
                i += 2
                continue
        elif char == quote:
            return False
        i += 1
    return True


def parse_dotenv_value(key: str, value: str, dotenv: dict[str, str]) -> None:
    import re

    if len(value) <= 1:
        dotenv[key] = value
        return

    single_quoted = False
    if value[0] == "'" and value[-1] == "'":
        single_quoted = True
        value = value[1:-1]
    elif value[0] == '"' and value[-1] == '"':
        value = value[1:-1]
        value = value.replace("\\n", "\n").replace("\\r", "\r")
        value = re.sub(r"\\([^$])", r"\1", value)

    if not single_quoted:
        value = dotenv_expand_env(value, dotenv)

    dotenv[key] = value


def dotenv_expand_env(value: str, dotenv: dict[str, str]) -> str:
    def expander(text: str) -> str:
        env_key, default, has_default = split_key_and_default(text, ":-")
        if env_key in dotenv:
            return dotenv[env_key]
        env_value = os.environ.get(env_key, "")
        if not env_value and has_default:
            return default
        return env_value

    out = []
    while True:
        index = value.find("\\$")
        if index < 0:
            break
        out.append(os_expand(value[:index], expander))
        out.append("$")
        value = value[index + 2 :]
    out.append(os_expand(value, expander))
    return "".join(out)


def split_key_and_default(value: str, sep: str):
    before, found, after = value.partition(sep)
    if not found:
        return value, "", False
    return before, after, True


def os_expand(value: str, mapping) -> str:
    out = []
    i = 0
    while i < len(value):
        char = value[i]
        if char != "$":
            out.append(char)
            i += 1
            continue
        if i + 1 >= len(value):
            out.append("$")
            break
        if value[i + 1] == "{":
            end = value.find("}", i + 2)
            if end < 0:
                out.append("$")
                i += 1
                continue
            out.append(mapping(value[i + 2 : end]))
            i = end + 1
            continue
        j = i + 1
        while j < len(value) and (value[j].isalnum() or value[j] == "_"):
            j += 1
        if j == i + 1:
            out.append("$")
            i += 1
        else:
            out.append(mapping(value[i + 1 : j]))
            i = j
    return "".join(out)


# ---------------------------------------------------------------------------
# Command table
# ---------------------------------------------------------------------------


class Command:
    __slots__ = ("name", "desc", "action", "args", "aliases", "private")

    def __init__(
        self,
        name: str,
        desc: str,
        action: str,
        args: list[str],
        aliases: list[str],
        private: bool = False,
    ) -> None:
        self.name = name
        self.desc = desc
        self.action = action
        self.args = args
        self.aliases = aliases
        self.private = private


COMMANDS = [
    Command("allow", "Grants direnv permission to load the given .envrc or .env file.", "allow", ["[PATH_TO_RC]"], ["permit", "grant"]),
    Command("apply_dump", "Accepts a filename containing `direnv dump` output and generates a series of bash export statements to apply the given env", "apply_dump", ["FILE"], [], True),
    Command("show_dump", "Show the data inside of a dump for debugging purposes", "show_dump", ["DUMP"], [], True),
    Command("check-required", "Checks if required files have been allowed", "check_required", ["SHELL", "ENVRC_PATH", "PATH..."], [], True),
    Command("block", "Revokes the authorization of a given .envrc or .env file.", "deny", ["[PATH_TO_RC]"], ["deny", "disallow", "revoke"]),
    Command("dotenv", "Transforms a .env file to evaluatable `export KEY=PAIR` statements", "dotenv", ["[SHELL]", "[PATH_TO_DOTENV]"], [], True),
    Command("dump", "Used to export the inner bash state at the end of execution", "dump", ["[SHELL]", "[FILE]"], [], True),
    Command("edit", "Opens PATH_TO_RC or the current .envrc or .env into an $EDITOR and allow\n  the file to be loaded afterwards.", "edit", ["[PATH_TO_RC]"], []),
    Command("exec", "Executes a command after loading the first .envrc or .env found in DIR", "exec", ["DIR", "COMMAND", "[...ARGS]"], []),
    Command("export", "Loads an .envrc or .env and prints the diff in terms of exports.\n  Supported SHELL values are: " + supported_shell_list(), "export", ["SHELL"], []),
    Command("fetchurl", "Fetches a given URL into direnv's CAS", "fetchurl", ["<url>", "[<integrity-hash>]"], []),
    Command("help", "Shows this help", "help", ["[SHOW_PRIVATE]"], ["--help"]),
    Command("hook", "Used to setup the shell hook", "hook", ["SHELL"], []),
    Command("prune", "Removes old allowed and required files", "prune", [], []),
    Command("reload", "Triggers an env reload", "reload", [], []),
    Command("status", "Prints some debug status information", "status", ["[--json]"], []),
    Command("stdlib", "Displays the stdlib available in the .envrc execution context", "stdlib", [], []),
    Command("version", "prints the version or checks that direnv is no older than VERSION_AT_LEAST.", "version", ["[VERSION_AT_LEAST]"], ["--version"]),
    Command("watch", "Adds a path to the list that direnv watches for changes", "watch", ["SHELL", "PATH..."], [], True),
    Command("watch-dir", "Recursively adds a directory to the list that direnv watches for changes", "watch_dir", ["SHELL", "DIR"], [], True),
    Command("watch-list", "Pipe pairs of `mtime path` to stdin to build a list of files to watch.", "watch_list", ["[SHELL]"], [], True),
    Command("watch-print", "prints the watched paths", "watch_print", ["[--null]"], [], True),
    Command("current", "Reports whether direnv's view of a file is current (or stale)", "current", ["PATH"], [], True),
    Command("log", "Logs a given message", "log", ["[--status | --error]", "<message>"], []),
]

COMMANDS_BY_NAME: dict[str, Command] = {}
for _command in COMMANDS:
    COMMANDS_BY_NAME[_command.name] = _command
    for _alias in _command.aliases:
        COMMANDS_BY_NAME[_alias] = _command


def dispatch(env: dict[str, str], argv: list[str]) -> None:
    if not argv:
        command = COMMANDS_BY_NAME["help"]
        args = ["help"]
    else:
        command = COMMANDS_BY_NAME.get(argv[0])
        if command is None:
            raise DirenvError(f'command "{argv[0]}" not found')
        args = [argv[0]] + argv[1:]

    action = command.action

    # Commands that do not need configuration.
    if action == "help":
        cmd_help(env, args)
        return
    if action == "version":
        cmd_version(env, args)
        return
    if action == "dump":
        cmd_dump(env, args)
        return
    if action == "apply_dump":
        cmd_apply_dump(env, args)
        return
    if action == "show_dump":
        cmd_show_dump(env, args)
        return
    if action == "dotenv":
        cmd_dotenv(env, args)
        return
    if action == "watch":
        cmd_watch(env, args)
        return
    if action == "watch_dir":
        cmd_watch_dir(env, args)
        return
    if action == "watch_list":
        cmd_watch_list(env, args)
        return
    if action == "watch_print":
        cmd_watch_print(env, args)
        return
    if action == "current":
        cmd_current(env, args)
        return

    config = Config(env)

    if action == "allow":
        cmd_allow(env, args, config)
    elif action == "deny":
        cmd_deny(env, args, config)
    elif action == "check_required":
        cmd_check_required(env, args, config)
    elif action == "export":
        cmd_export(env, args, config)
    elif action == "exec":
        cmd_exec(env, args, config)
    elif action == "hook":
        cmd_hook(env, args, config)
    elif action == "stdlib":
        cmd_stdlib(env, args, config)
    elif action == "status":
        cmd_status(env, args, config)
    elif action == "reload":
        cmd_reload(env, args, config)
    elif action == "log":
        cmd_log(env, args, config)
    elif action == "fetchurl":
        cmd_fetchurl(env, args, config)
    elif action == "prune":
        cmd_prune(env, args, config)
    elif action == "edit":
        cmd_edit(env, args, config)
    else:  # pragma: no cover - safety net
        raise DirenvError(f"command \"{args[0]}\" not found")


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    env = dict(os.environ)
    # direnv removes PWD from the process: it may contain symbolic links.
    os.environ.pop("PWD", None)
    # Shell escapes pass non-UTF-8 bytes through as surrogates (for example
    # the tcsh raw-byte emission); re-encode them unchanged on the way out.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="surrogateescape")
    setup_logging(env)
    try:
        dispatch(env, argv)
        return 0
    except DirenvError as exc:
        sys.stderr.write(f"{ERROR_COLOR}direnv: error {exc}{CLEAR_COLOR}\n")
        return 1
    except CheckFailed as exc:
        sys.stderr.write(f"{ERROR_COLOR}direnv: error {exc}{CLEAR_COLOR}\n")
        return 1
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
