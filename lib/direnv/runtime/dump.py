"""Read and parse the environment dump produced by a runtime evaluation."""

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


# PROTOTYPE (proto-watch-protocol): parse dumps written to a file by shell
# builtins, so no Python subprocess is needed at evaluation exit.
def read_nul_dump(path: str) -> dict[str, str]:
    with open(path, "rb") as source:
        data = source.read()
    result: dict[str, str] = {}
    for entry in data.split(b"\0"):
        if b"=" not in entry:
            continue
        key, value = entry.split(b"=", 1)
        result[key.decode("utf-8", "surrogateescape")] = value.decode("utf-8", "surrogateescape")
    return result


def _read_word(text: str, start: int) -> "tuple[str, int]":
    out: list[str] = []
    index = start
    while index < len(text):
        char = text[index]
        if char == "\n":
            break
        if char == "'":
            index += 1
            while index < len(text) and text[index] != "'":
                out.append(text[index])
                index += 1
            index += 1
        elif char == '"':
            index += 1
            while index < len(text) and text[index] != '"':
                if text[index] == "\\" and index + 1 < len(text):
                    index += 1
                    out.append(text[index])
                else:
                    out.append(text[index])
                index += 1
            index += 1
        elif char == "\\" and index + 1 < len(text) and text[index + 1] != "\n":
            index += 1
            out.append(text[index])
            index += 1
        else:
            out.append(char)
            index += 1
    return "".join(out), index


def preserve_non_shell_keys(parsed: dict[str, str], initial_env: dict[str, str]) -> dict[str, str]:
    """Keep env keys that a POSIX shell cannot name or export.

    ``export -p`` cannot represent names such as ``ProgramFiles(x86)``. They
    are not changed by an Envrc, so they must survive the dump.
    """
    import re

    merged = dict(parsed)
    for key, value in initial_env.items():
        if key not in merged and not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", key):
            merged[key] = value
    return merged


def read_export_dump(path: str) -> dict[str, str]:
    """Parse the POSIX-shell export listing written by dash's export -p."""
    with open(path, "r", encoding="utf-8", newline="", errors="surrogateescape") as source:
        text = source.read()
    result: dict[str, str] = {}
    index = 0
    while index < len(text):
        if text.startswith("export ", index):
            index += len("export ")
        elif text.startswith("declare -x ", index):
            index += len("declare -x ")
        else:
            newline = text.find("\n", index)
            index = len(text) if newline < 0 else newline + 1
            continue
        equals = text.find("=", index)
        if equals < 0:
            break
        key = text[index:equals]
        value, index = _read_word(text, equals + 1)
        result[key] = value
        if index < len(text) and text[index] == "\n":
            index += 1
    return result
