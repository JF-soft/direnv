from __future__ import annotations

from ..core.configuration import Config
from ..core.errors import DirenvError
from ..core.paths import (
    file_exists,
    file_hash,
    path_hash,
)
import os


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
                # The first line is the RC path; later lines hold metadata.
                envrc = fh.readline().strip()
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
