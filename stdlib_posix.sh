#!/bin/sh
# POSIX standard library for direnv. First slice: evaluation entry point only.
#
# The interpreter is passed the executable path by the runtime, so no Bash
# specific quoting or command substitution is needed here.

direnv=${DIRENV_EXE_PATH:-$(command -v direnv)}
direnv_config_dir=${DIRENV_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/direnv}

# Ignored by the diff, like the upstream stdlib does.
export DIRENV_IN_ENVRC=1

__main__() {
  # Reserve stdout for the environment dump and move diagnostics to stderr.
  exec 3>&1
  exec 1>&2

  __dump_at_exit() {
    ret=$?
    "$direnv" dump json "" >&3
    trap - 0
    exit "$ret"
  }
  trap __dump_at_exit 0

  # User extensions and helpers are loaded here in the next slice.
  . "$1"
}
