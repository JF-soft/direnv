"""Diagnostic output used by the core and the entry point."""

from __future__ import annotations

import sys
import time

from .constants import CLEAR_COLOR, DEFAULT_LOG_FORMAT, DIRENV_DEBUG, ERROR_COLOR
from .environment import env_is_true

DEBUGGING = False


def setup_logging(env: dict[str, str]) -> None:
    global DEBUGGING
    DEBUGGING = env_is_true(env, DIRENV_DEBUG)


def log_msg(text: str) -> None:
    sys.stderr.write(text + "\n")
    sys.stderr.flush()


def log_debug(message: str) -> None:
    if not DEBUGGING:
        return
    stamp = time.strftime("%H:%M:%S")
    log_msg(f"{stamp} direnv: {message}")


def log_error(config: "Config | None", message: str) -> None:
    if config is not None and config.log_color:
        log_msg(f"{ERROR_COLOR}{DEFAULT_LOG_FORMAT % message}{CLEAR_COLOR}")
    else:
        log_msg(DEFAULT_LOG_FORMAT % message)


def log_status(config: "Config", message: str) -> None:
    if config.log_filter is not None and not config.log_filter.search(message):
        return
    fmt = config.log_format
    if not fmt:
        return
    if config.log_color:
        fmt = CLEAR_COLOR + fmt
    try:
        text = fmt % message
    except (TypeError, ValueError):
        text = fmt + message
    log_msg(text)
