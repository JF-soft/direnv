"""Errors shared by the core modules and the entry point."""


class DirenvError(Exception):
    """Controlled direnv error."""


class CheckFailed(Exception):
    """A watched file changed or disappeared."""
