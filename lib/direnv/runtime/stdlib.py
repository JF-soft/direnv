"""Locate and cache the standard library used by an evaluation runtime."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from ..core.errors import DirenvError

if TYPE_CHECKING:
    from ..core.configuration import Config

# lib/direnv/runtime/stdlib.py -> lib/, the directory of the public entry point.
# Keeping this as the base preserves lookup in both the checkout (repo root)
# and the installed layout (/usr/share/direnv).
_here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))


def stdlib_text(filename: str = "stdlib.sh") -> str:
    """Locate and read a runtime library next to the program or installed."""
    candidates: list[str] = []
    if filename == "stdlib.sh":
        candidates.append(os.environ.get("DIRENV_STDLIB", ""))
    candidates.extend(
        (
            os.path.join(_here, filename),
            os.path.join(os.path.dirname(_here), filename),
            "/usr/share/direnv/" + filename,
            "/usr/local/share/direnv/" + filename,
        )
    )
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            with open(candidate, "r", encoding="utf-8") as fh:
                return fh.read()
    raise DirenvError(f"could not find {filename}")


def stdlib_file(config: "Config", filename: str, text: str) -> "tuple[str, bool]":
    """Return a cached path for ``text`` and whether the caller must delete it.

    Rewriting only when the content changes keeps evaluation cheap: it does
    not spawn a second Python process. Falls back to a temporary file when
    the cache directory is not usable.
    """
    import tempfile

    try:
        os.makedirs(config.cache_dir, mode=0o755, exist_ok=True)
        path = os.path.join(config.cache_dir, filename)
        if _file_has_content(path, text):
            return path, False
        fd, tmp_path = tempfile.mkstemp(
            prefix="direnv-" + filename + "-", suffix=".sh", dir=config.cache_dir
        )
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp_path, path)
        return path, False
    except OSError:
        fd, path = tempfile.mkstemp(prefix="direnv-" + filename + "-", suffix=".sh")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        return path, True


def _file_has_content(path: str, text: str) -> bool:
    try:
        with open(path, "r", encoding="utf-8", newline="") as fh:
            return fh.read() == text
    except OSError:
        return False
