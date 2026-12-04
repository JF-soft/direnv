"""Resolve the evaluator selected by the core.

Selection lives here so the core only depends on the Runtime contract. The
evaluator is imported on first use: most commands never load an environment.
An unavailable or unknown runtime is an error; there is no silent fallback
to the traditional Bash backend.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..core.errors import DirenvError

if TYPE_CHECKING:
    from .interface import Runtime


def runtime_for(identifier: str) -> Runtime:
    """Return the evaluator for an explicit runtime identifier."""
    if identifier == "bash":
        from .bash import BashRuntime

        return BashRuntime()
    if identifier == "posix":
        from .posix import PosixRuntime

        return PosixRuntime()
    raise DirenvError(f"runtime '{identifier}' is not available")
