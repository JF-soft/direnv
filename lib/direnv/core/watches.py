"""Watch list and file timestamp registry."""

from __future__ import annotations

import os
import stat
import time

from .environment import gzenv_marshal, gzenv_unmarshal
from .errors import CheckFailed, DirenvError
from .logging import log_debug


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
            log_debug(
                f"Check: {self.path}: stale (stat: {int(st.st_mtime)}, lastcheck: {self.modtime})"
            )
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

    def update_dir(self, directory: str) -> None:
        """Register a directory and every path beneath it in the Watch list."""
        if not os.path.exists(directory):
            raise DirenvError(f"dir '{directory}' does not exist")

        def walk(path: str) -> None:
            st = get_latest_stat(path)
            self.new_time(path, int(st.st_mtime), True)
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
