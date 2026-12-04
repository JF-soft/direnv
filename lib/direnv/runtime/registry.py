"""Resolve the evaluator used by the shared core.

Selection lives here so the core only depends on the Runtime contract. The
default evaluator is imported on first use: most commands never evaluate a
Configuration file.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .interface import Runtime


def default_runtime() -> Runtime:
    """Return the traditional Bash evaluator."""
    from .bash import BashRuntime

    return BashRuntime()
