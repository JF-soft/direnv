"""Environment representation, serialization and diffing."""

from __future__ import annotations

from .constants import (
    DIRENV_CONFIG,
    DIRENV_EXE_PATH,
    DIRENV_BASH,
    DIRENV_DIFF,
    DIRENV_DIR,
    DIRENV_DUMP_FILE_PATH,
    DIRENV_FILE,
    DIRENV_POSIX_SH,
    DIRENV_RUNTIME,
    DIRENV_WATCHES,
)
from .errors import DirenvError


def env_is_true(env: dict[str, str], key: str) -> bool:
    value = env.get(key, "")
    return value == "1" or value.lower() == "true"


def to_go_env(env: dict[str, str]) -> dict[str, str]:
    """Return the environment in the format expected by subprocess."""
    return {str(k): str(v) for k, v in env.items()}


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
# Environment diff
# ---------------------------------------------------------------------------

IGNORED_KEYS = {
    DIRENV_CONFIG,
    DIRENV_EXE_PATH,
    DIRENV_BASH,
    DIRENV_POSIX_SH,
    DIRENV_RUNTIME,
    # PROTOTYPE (proto-watch-protocol): internal channel, not exported state.
    "DIRENV_PROTO_WATCH_FILE",
    "DIRENV_PROTO_DUMP_FILE",
    "DIRENV_PROTO_DUMP_FORMAT",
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
