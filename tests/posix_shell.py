"""Resolve the POSIX interpreter used by the cross-runtime tests.

``DIRENV_POSIX_SH`` lets a developer run the contract against another POSIX sh
(for example busybox sh exposed as a single executable) without changing the
default dash coverage. The runtime itself takes one executable path, so a
multi-call binary must be reached through a symlink named ``sh``.
"""

from __future__ import annotations

import os
import shutil


def posix_sh() -> str:
    """Return the configured POSIX shell, dash, or an empty string."""
    configured = os.environ.get("DIRENV_POSIX_SH", "")
    if configured:
        return shutil.which(configured) or configured
    return shutil.which("dash") or ""
