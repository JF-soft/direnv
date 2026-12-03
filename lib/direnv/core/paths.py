"""Configuration file discovery, hashes and XDG path resolution."""

from __future__ import annotations

import os
import stat
import time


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
