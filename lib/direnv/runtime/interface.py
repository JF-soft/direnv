"""Contract between the core and an environment evaluation runtime.

A runtime evaluates an authorized Configuration file and returns the final
environment together with an error, if any. The core does not need to know
which interpreter or standard library the runtime uses.
"""

from __future__ import annotations

from typing import Any, Protocol


class Runtime(Protocol):
    """The seam used by the core to evaluate a Configuration file."""

    identifier: str
    library_version: str

    def load(
        self, rc: Any, previous_env: dict[str, str]
    ) -> tuple[dict[str, str], Exception | None]:
        """Evaluate ``rc`` and return the resulting environment and error."""
        ...
