"""Read the environment dump produced by a runtime evaluation."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import subprocess


def read_dump(proc: "subprocess.Popen[bytes]") -> "tuple[dict[str, str] | None, Exception | None]":
    """Read the JSON dump from stdout and return the environment and error."""
    buf = bytearray()
    assert proc.stdout is not None
    while True:
        line = proc.stdout.readline()
        buf.extend(line)
        if not line or line == b"}\n":
            break
    proc.stdout.close()
    try:
        parsed = json.loads(buf.decode("utf-8"))
        if isinstance(parsed, dict) and all(isinstance(v, str) for v in parsed.values()):
            return parsed, None
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, exc
    return None, None
