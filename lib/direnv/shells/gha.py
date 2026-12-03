"""GitHub Actions adapter."""

import os
import sys

from ..core.errors import DirenvError
from .base import Shell


class GhaShell(Shell):
    """GitHub Actions ``$GITHUB_ENV`` support (upstream shell_gha.go).

    Each value is written as a heredoc-style ``KEY<<DELIMITER`` block with a
    random delimiter, so multi-line values reach the Actions runner intact.
    Removals are a no-op: the runner overwrites the environment file.
    """

    name = "gha"

    @staticmethod
    def _valid_key(key: str) -> bool:
        """Go's ``^[A-Za-z_][A-Za-z0-9_]*$`` without importing ``re``."""
        if not key:
            return False
        first = key[0]
        if first != "_" and not ("A" <= first <= "Z") and not ("a" <= first <= "z"):
            return False
        for char in key[1:]:
            if (
                char != "_"
                and not ("0" <= char <= "9")
                and not ("A" <= char <= "Z")
                and not ("a" <= char <= "z")
            ):
                return False
        return True

    def hook(self) -> str:
        raise DirenvError("Hook not implemented for GitHub Actions shell")

    @staticmethod
    def _generate_delimiter() -> str:
        return "ghadelimiter_" + os.urandom(16).hex()

    def _export(self, key: str, value: str) -> str:
        delimiter = self._generate_delimiter()
        if delimiter in key or delimiter in value:
            sys.stderr.write(
                f"direnv: Delimiter collision detected for key {key}, "
                "regenerating delimiter\n"
            )
            delimiter = self._generate_delimiter()
            if delimiter in key or delimiter in value:
                raise DirenvError(
                    f"delimiter collision after regeneration for key {key}"
                )
        return f"{key}<<{delimiter}\n{value}\n{delimiter}\n"

    def _check_key(self, key: str) -> bool:
        if self._valid_key(key):
            return True
        sys.stderr.write(f"direnv: Skipping invalid environment variable key: {key}\n")
        return False

    def export(self, export: dict[str, str | None]) -> str:
        out = []
        for key, value in export.items():
            if not self._check_key(key):
                continue
            if value is None:
                continue
            out.append(self._export(key, value))
        return "".join(out)

    def dump(self, env: dict[str, str]) -> str:
        out = []
        for key, value in env.items():
            if not self._check_key(key):
                continue
            out.append(self._export(key, value))
        return "".join(out)


